import io
import json
import re
from html import unescape
from unittest.mock import patch

from models import db, AnalysisJob, ClientReview, Project, BriefUpdate
from services.analysis import analyze
from services.providers import analyse_with_provider
from test_app import app, csrf, register


class ImmediateThread:
    def __init__(self, target, args, daemon):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)


def save_project(client):
    token = csrf(client, '/new')
    page = client.post('/new', data={'csrf': token, 'title': 'Site',
        'client': 'Bakery', 'original': 'Build a modern website quickly.'})
    draft = unescape(re.search(r'name="draft" value="([^"]+)"', page.get_data(as_text=True)).group(1))
    response = client.post('/save', data={'csrf': token, 'draft': draft, 'summary': 'Website',
        'req_text': ['Build a website'], 'req_kind': ['Deliverable'],
        'req_status': ['Confirmed'], 'req_quote': ['website'],
        'question_text': ['When is it due?'], 'question_answer': [''],
        'deliverable_name': ['Website'], 'deliverable_description': ['Build site'],
        'deliverable_done': ['0']})
    assert response.status_code == 302
    return response.headers['Location']


def test_background_analysis_and_reanalysis(app, monkeypatch):
    monkeypatch.setattr('services.jobs.Thread', ImmediateThread)
    client = app.test_client()
    register(client)
    token = csrf(client, '/new')
    original = '  Build a modern website quickly.\n'
    response = client.post('/analysis/start', data={'csrf': token, 'title': 'Site',
        'original': original, 'provider': 'local'}, headers={'X-Requested-With': 'XMLHttpRequest'})
    assert response.status_code == 200
    status = client.get(response.json['status_url']).json
    assert status['stage'] == 'Complete'
    page = client.get(status['result_url'])
    assert page.status_code == 200 and b'Readiness' in page.data
    with app.app_context():
        job = AnalysisJob.query.first()
        assert job.original == original and job.readiness is not None
    assert client.post('/analysis/start', data={'csrf': token, 'title': 'Site',
        'original': original, 'provider': 'gemini'}, headers={'X-Requested-With': 'XMLHttpRequest'}).status_code == 400
    path = save_project(client)
    project_id = int(path.rsplit('/', 1)[1])
    response = client.post('/analysis/start', data={'csrf': token, 'project_id': project_id,
        'provider': 'local'}, headers={'X-Requested-With': 'XMLHttpRequest'})
    status = client.get(response.json['status_url']).json
    assert status['stage'] == 'Complete'
    assert client.get(status['result_url']).status_code == 200
    with app.app_context():
        assert Project.query.count() == 1
    other = app.test_client()
    register(other, 'other@example.com')
    assert other.get(response.json['status_url']).status_code == 404


def test_client_review_and_import(app):
    owner = app.test_client()
    register(owner)
    path = save_project(owner)
    token = csrf(owner, path)
    invite = owner.post(path + '/invite', data={'csrf': token})
    assert invite.status_code == 200
    link = unescape(re.search(r'id="invite-link"[^>]*value="([^"]+)"', invite.get_data(as_text=True)).group(1))
    secret = link.split('#')[1]
    guest = app.test_client()
    guest_csrf = csrf(guest, '/client-review')
    assert guest.post('/client-review', data={'csrf': guest_csrf, 'token': secret}).status_code == 200
    result = guest.post('/client-review', data={'csrf': guest_csrf, 'token': secret,
        'action': 'submit', 'confirmed_text': ['Build a bakery website'],
        'answer': ['15 January'], 'agree': 'yes'})
    assert result.status_code == 200
    with app.app_context():
        review_id = ClientReview.query.first().id
    assert owner.post(path + '/reviews/' + str(review_id) + '/approve', data={'csrf': token}).status_code == 302
    assert b'Build a bakery website' in owner.get(path).data
    exported = owner.get(path + '/export')
    assert exported.status_code == 200
    imported = owner.post('/import', data={'csrf': token,
        'project_file': (io.BytesIO(exported.data), 'brief.json')}, content_type='multipart/form-data')
    assert imported.status_code == 302
    with app.app_context():
        assert Project.query.count() == 2
        assert ClientReview.query.first().status == 'Approved'


def test_ai_providers_require_consent_and_validate_quotes(monkeypatch):
    original = 'Build a website.'
    data = analyze(original)
    for provider, prefix in [('gemini', 'GEMINI'), ('openai', 'OPENAI'), ('groq', 'GROQ')]:
        monkeypatch.setenv(prefix + '_API_KEY', 'test-key')
        monkeypatch.setenv(prefix + '_MODEL', 'test-model')
        with __import__('pytest').raises(ValueError):
            analyse_with_provider(original, provider)
        payload = ({'candidates': [{'content': {'parts': [{'text': json.dumps(data)}]}}]}
                   if provider == 'gemini' else {'choices': [{'message': {'content': json.dumps(data)}}]})
        with patch('services.providers.urlopen', return_value=io.BytesIO(json.dumps(payload).encode())) as send:
            assert analyse_with_provider(original, provider, consent=True) == data
            assert 'test-key' not in send.call_args.args[0].full_url


def test_manual_ai_referral(app):
    client = app.test_client()
    register(client)
    token = csrf(client, '/new')
    original = 'Build a website.'
    data = analyze(original)
    form = dict(csrf=token, title='Site', client='', original=original, ai_response=json.dumps(data))
    assert client.post('/analysis/import-ai', data=form).status_code == 200
    data['requirements'][0]['quote'] = 'invented quotation'
    form['ai_response'] = json.dumps(data)
    assert client.post('/analysis/import-ai', data=form).status_code == 400


def test_request_draft_import_and_reanalyse(app, monkeypatch):
    monkeypatch.setattr('services.jobs.Thread', ImmediateThread)
    client = app.test_client()
    register(client)
    path = save_project(client)
    token = csrf(client, path)
    imported = client.post(path + '/request', data={'csrf': token, 'intent': 'analyse',
        'original': 'ignored', 'request_file': (io.BytesIO(b'Build a bakery website.'), 'request.txt')},
        content_type='multipart/form-data')
    assert imported.status_code == 302 and imported.headers['Location'].endswith('/analyse')
    with app.app_context():
        project = Project.query.first()
        assert project.pending_request == 'Build a bakery website.'
        assert project.original_request == 'Build a modern website quickly.'
        project_id = project.id
    started = client.post('/analysis/start', data={'csrf': token, 'project_id': project_id,
        'use_pending': 'yes', 'provider': 'local'}, headers={'X-Requested-With': 'XMLHttpRequest'})
    status = client.get(started.json['status_url']).json
    page = client.get(status['result_url']).get_data(as_text=True)
    draft = unescape(re.search(r'name="draft" value="([^"]+)"', page).group(1))
    saved = client.post('/save', data={'csrf': token, 'draft': draft, 'summary': 'Bakery site',
        'req_text': ['Build a website'], 'req_kind': ['Deliverable'],
        'req_status': ['Confirmed'], 'req_quote': ['website']})
    assert saved.status_code == 302
    with app.app_context():
        project = Project.query.first()
        assert project.original_request == 'Build a bakery website.' and project.pending_request is None
        assert any('original_request' in update.updated_content for update in BriefUpdate.query.all())


def test_branded_menu_and_login_redirect(app):
    client = app.test_client()
    assert client.get('/').headers['Location'] == '/login'
    menu = client.get('/menu')
    assert menu.status_code == 200
    assert b'Team ByteX' in menu.data and b'Code of Duty Hackathon' in menu.data
    for path in ('/login', '/register', '/privacy', '/home'):
        page = client.get(path)
        assert b'Team ByteX' not in page.data and b'Code of Duty Hackathon' not in page.data
    assert b'auth/login' not in menu.data
    assert client.get('/login').status_code == 200
    register(client)
    assert client.get('/').headers['Location'] == '/dashboard'
    assert b'Team ByteX' not in client.get('/dashboard').data
    assert client.get('/dashboard').status_code == 200
    token = csrf(client, '/dashboard')
    client.post('/logout', data={'csrf': token})
    response = client.post('/login?next=/menu', data={'csrf': csrf(client),
        'email': 'one@example.com', 'password': 'test-password-123'})
    assert response.headers['Location'] == '/menu'
    client.post('/logout', data={'csrf': csrf(client, '/dashboard')})
    response = client.post('/login?next=//evil.example', data={'csrf': csrf(client),
        'email': 'one@example.com', 'password': 'test-password-123'})
    assert response.headers['Location'].endswith('/dashboard')
