import json
from flask import Blueprint, render_template, request, redirect, url_for, abort, flash, send_file, Response
from flask_login import login_required, current_user
from itsdangerous import URLSafeTimedSerializer, BadSignature
from flask import current_app
from models import db, Project, BriefUpdate
from services.analysis import analyze, validate_content
from services.projects import snapshot, apply_content
from services.export import make_pdf
from services.providers import PROVIDERS, configured, analyse_with_provider
from services.jobs import project_fingerprint

projects = Blueprint('projects', __name__)


def owned(project_id):
    project = Project.query.filter_by(id=project_id, user_id=current_user.id).first()
    if not project:
        abort(404)
    return project


def signer():
    return URLSafeTimedSerializer(current_app.secret_key, salt='project-draft')


@projects.route('/new', methods=['GET', 'POST'])
@login_required
def new():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        client = request.form.get('client', '').strip()
        original = request.form.get('original', '')
        if not title or len(title) > 120 or len(client) > 120 or not original.strip() or len(original) > 10000:
            flash('Enter a title and request within the displayed limits.', 'error')
            return render_template('new.html', title=title, client=client, original=original), 400
        provider = request.form.get('provider', 'local')
        try:
            data = analyse_with_provider(original, provider, request.form.get('consent') == 'yes')
        except ValueError as exc:
            flash(str(exc), 'error')
            return render_template('new.html', title=title, client=client, original=original,
                providers=PROVIDERS, configured=configured), 400
        token = signer().dumps(dict(user_id=current_user.id, title=title, client=client, original=original))
        return render_template('review.html', data=data, original=original, title=title, client=client, draft=token)
    return render_template('new.html', title='', client='', original='', providers=PROVIDERS, configured=configured)


def read_content():
    f = request.form
    requirements = [dict(text=t, kind=k, status=s, quote=q) for t,k,s,q in zip(
        f.getlist('req_text'), f.getlist('req_kind'), f.getlist('req_status'), f.getlist('req_quote')) if t.strip()]
    questions = [dict(text=t, answer=a, status='Pending') for t,a in zip(
        f.getlist('question_text'), f.getlist('question_answer')) if t.strip()]
    deliverables = [dict(name=t, description=d, completed=c == '1')
        for t,d,c in zip(f.getlist('deliverable_name'), f.getlist('deliverable_description'),
                         f.getlist('deliverable_done')) if t.strip()]
    return dict(summary=f.get('summary', ''), requirements=requirements, questions=questions,
                deliverables=deliverables)


@projects.post('/save')
@login_required
def save():
    try:
        draft = signer().loads(request.form.get('draft', ''), max_age=86400)
    except BadSignature:
        abort(400, 'Draft expired. Create a new brief.')
    if draft.get('user_id') != current_user.id:
        abort(403)
    try:
        data = validate_content(read_content(), draft['original'])
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        flash(str(exc), 'error')
        return render_template('review.html', data=locals().get('data') or read_content(),
            original=draft['original'], title=draft['title'], client=draft['client'], draft=request.form['draft']), 400
    if draft.get('project_id'):
        project = owned(draft['project_id'])
        if project_fingerprint(project) != draft.get('baseline'):
            abort(409, 'This project changed while you analysed it. Start a new analysis.')
        if project.original_request != draft['original']:
            db.session.add(BriefUpdate(project_id=project.id, updated_content={
                'original_request': project.original_request, 'brief': snapshot(project)}))
            project.original_request = draft['original']
            if project.pending_request == draft['original']:
                project.pending_request = None
    else:
        project = Project(user_id=current_user.id, project_title=draft['title'], client_name=draft['client'],
                          original_request=draft['original'])
    apply_content(project, data)
    flash('Brief saved.', 'success')
    return redirect(url_for('projects.view', project_id=project.id))


@projects.get('/projects')
@login_required
def history():
    items = Project.query.filter_by(user_id=current_user.id).order_by(Project.updated_at.desc()).all()
    return render_template('history.html', projects=items)


@projects.get('/projects/<int:project_id>')
@login_required
def view(project_id):
    project = owned(project_id)
    return render_template('detail.html', project=project, data=snapshot(project))


@projects.route('/projects/<int:project_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(project_id):
    project = owned(project_id)
    data = snapshot(project)
    if request.method == 'POST':
        try:
            data = read_content()
            validate_content(data, project.original_request)
            apply_content(project, data)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            flash(str(exc), 'error')
        else:
            flash('Changes saved.', 'success')
            return redirect(url_for('projects.view', project_id=project.id))
    return render_template('review.html', data=data, original=project.original_request,
        title=project.project_title, client=project.client_name, project=project)


@projects.post('/projects/<int:project_id>/delete')
@login_required
def delete(project_id):
    project = owned(project_id)
    db.session.delete(project)
    db.session.commit()
    flash('Project deleted.', 'success')
    return redirect(url_for('projects.history'))


@projects.get('/projects/<int:project_id>/pdf')
@login_required
def pdf(project_id):
    project = owned(project_id)
    return send_file(make_pdf(project, snapshot(project)), mimetype='application/pdf',
                     as_attachment=True, download_name=f'briefready-{project.id}.pdf')

