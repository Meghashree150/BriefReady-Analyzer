import re
from html import unescape
import pytest
from app import create_app
from models import db, User, Project
from services.analysis import analyze, validate_content


@pytest.fixture
def app(tmp_path):
    app = create_app({'TESTING': True, 'SECRET_KEY': 'test-secret',
                      'SQLALCHEMY_DATABASE_URI': 'sqlite:///' + str(tmp_path / 'test.db')})
    with app.app_context():
        db.create_all()
    yield app


def csrf(client, path='/login'):
    page = client.get(path).get_data(as_text=True)
    return unescape(re.search(r'name="csrf" value="([^"]+)"', page).group(1))


def register(client, email='one@example.com'):
    return client.post('/register', data={'csrf': csrf(client, '/register'), 'full_name': 'Test User',
        'email': email, 'password': 'test-password-123', 'confirm_password': 'test-password-123'})


def test_auth(app):
    client = app.test_client()
    assert client.get('/dashboard').status_code == 302
    assert register(client).status_code == 302
    assert client.get('/dashboard').status_code == 200
    with app.app_context():
        user = User.query.first()
        assert user.password_hash != 'test-password-123'
        assert user.check_password('test-password-123')
    token = csrf(client, '/dashboard')
    assert client.post('/logout', data={'csrf': token}).status_code == 302
    assert client.get('/dashboard').status_code == 302
    assert register(client).status_code == 200
    assert client.post('/login', data={'csrf': csrf(client), 'email': 'one@example.com',
                                       'password': 'test-password-123'}).status_code == 302


def test_analysis():
    original = 'Build a modern website quickly.'
    data = analyze(original)
    assert any(r['status'] == 'Confirmed' and r['kind'] == 'Deliverable' for r in data['requirements'])
    assert any(r['status'] == 'Unclear' and r['quote'] == 'modern' for r in data['requirements'])
    assert any(r['status'] == 'Missing' and r['kind'] == 'Pages' for r in data['requirements'])
    assert data['questions'] and data['deliverables']
    assert all(r['quote'] in original for r in data['requirements'] if r['status'] != 'Missing')
    detailed = analyze('Build a website with 5 pages for students. We will provide the content. '
                       'Use blue and React. Deliver by 30 January. Include search. '
                       'Acceptance criteria are a working search.')
    assert not any(r['status'] == 'Missing' and r['kind'] in
                   ('Pages','Audience','Content','Design','Technical','Deadline','Features','Completion')
                   for r in detailed['requirements'])


def test_project_lifecycle_and_isolation(app):
    client = app.test_client()
    register(client)
    token = csrf(client, '/new')
    response = client.post('/new', data={'csrf': token, 'title': 'Site', 'client': 'Bakery',
                                        'original': 'Build a modern website quickly.'})
    assert response.status_code == 200
    draft = re.search(r'name="draft" value="([^"]+)"', response.get_data(as_text=True)).group(1)
    form = {'csrf': token, 'draft': unescape(draft), 'summary': 'A website',
            'req_text': ['Build a website'], 'req_kind': ['Deliverable'],
            'req_status': ['Confirmed'], 'req_quote': ['website'],
            'question_text': ['When is it due?'], 'question_answer': [''],
            'deliverable_name': ['Website'], 'deliverable_description': ['Build site'],
            'deliverable_done': ['0']}
    saved = client.post('/save', data=form)
    assert saved.status_code == 302
    path = saved.headers['Location']
    assert client.get(path).status_code == 200
    assert client.get('/projects').status_code == 200
    assert client.get(path + '/pdf').data.startswith(b'%PDF')
    form['summary'] = 'Updated website'
    form['deliverable_done'] = ['1']
    assert client.post(path + '/edit', data=form).status_code == 302
    assert b'Updated website' in client.get(path).data
    with app.app_context():
        project = Project.query.first()
        assert project.deliverables[0].is_completed
        assert len(project.updates) == 2
    other = app.test_client()
    register(other, 'two@example.com')
    assert other.get(path).status_code == 404
    assert other.get(path + '/pdf').status_code == 404
    assert other.post(path + '/delete', data={'csrf': csrf(other, '/dashboard')}).status_code == 404
    assert client.post(path + '/delete', data={'csrf': token}).status_code == 302
    assert client.get(path).status_code == 404


def test_validation(app):
    client = app.test_client()
    assert client.post('/register', data={}).status_code == 400
    register(client)
    token = csrf(client, '/new')
    assert client.post('/new', data={'csrf': token, 'title': '', 'original': ''}).status_code == 400
    data = analyze('Build a website.')
    data['requirements'][0]['quote'] = 'fabricated'
    with pytest.raises(ValueError):
        validate_content(data, 'Build a website.')

