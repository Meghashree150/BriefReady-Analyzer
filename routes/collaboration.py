import hashlib
import json
import os
import secrets
from datetime import timedelta, timezone
from flask import (Blueprint, Response, abort, flash, redirect, render_template, request, url_for)
from flask_login import current_user, login_required
from models import db, Project, ClientReview, now
from routes.projects import owned
from services.analysis import validate_content
from services.projects import snapshot, apply_content
from services.jobs import project_fingerprint
from services.providers import PROVIDERS, configured

collaboration = Blueprint('collaboration', __name__)


@collaboration.get('/projects/<int:project_id>/analyse')
@login_required
def reanalyze(project_id):
    return render_template('reanalyze.html', project=owned(project_id), providers=PROVIDERS, configured=configured)


@collaboration.route('/projects/<int:project_id>/request', methods=['GET', 'POST'])
@login_required
def edit_request(project_id):
    project = owned(project_id)
    if request.method == 'POST':
        original = request.form.get('original', '')
        upload = request.files.get('request_file')
        try:
            if upload and upload.filename:
                if not upload.filename.lower().endswith(('.txt', '.md')):
                    raise ValueError('Import a UTF-8 .txt or .md file.')
                raw = upload.read(40001)
                if len(raw) > 40000:
                    raise ValueError('The request file is too large.')
                original = raw.decode('utf-8-sig')
            if not original.strip() or len(original) > 10000:
                raise ValueError('Enter a request of up to 10,000 characters.')
        except (ValueError, UnicodeError) as exc:
            flash(str(exc), 'error')
            return render_template('edit_request.html', project=project, original=original), 400
        project.pending_request = original
        db.session.commit()
        flash('Request draft saved. Analyse it to update the brief.', 'success')
        if request.form.get('intent') == 'analyse':
            return redirect(url_for('collaboration.reanalyze', project_id=project.id))
        return redirect(url_for('projects.view', project_id=project.id))
    return render_template('edit_request.html', project=project,
                           original=project.pending_request if project.pending_request is not None else project.original_request)


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def active_review(token):
    if not token or len(token) > 100:
        abort(404)
    review = ClientReview.query.filter_by(token_hash=token_hash(token)).first()
    if not review:
        abort(404)
    expiry = review.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if expiry <= now() or review.status == 'Revoked':
        abort(404)
    return review


def confirmed_packet(project):
    data = snapshot(project)
    return {'confirmed': [r for r in data['requirements'] if r['status'] == 'Confirmed'],
            'questions': data['questions']}


@collaboration.post('/projects/<int:project_id>/invite')
@login_required
def invite(project_id):
    project = owned(project_id)
    token = secrets.token_urlsafe(32)
    review = ClientReview(project_id=project.id, token_hash=token_hash(token),
        baseline_hash=project_fingerprint(project), expires_at=now() + timedelta(days=7))
    db.session.add(review)
    db.session.commit()
    link = url_for('collaboration.client', _external=True,
                   _scheme='https' if os.getenv('APP_ENV') == 'production' else None) + '#' + token
    return render_template('invite.html', link=link, project=project)


@collaboration.route('/client-review', methods=['GET', 'POST'])
def client():
    if request.method == 'GET':
        return render_template('client_gate.html')
    token = request.form.get('token', '')
    review = active_review(token)
    if review.status != 'Pending':
        return render_template('client_done.html')
    project = review.project
    if project_fingerprint(project) != review.baseline_hash:
        return render_template('client_done.html', stale=True), 409
    packet = confirmed_packet(project)
    if request.form.get('action') == 'submit':
        if request.form.get('agree') != 'yes':
            abort(400, 'Please agree to the proposed brief before submitting.')
        texts = request.form.getlist('confirmed_text')
        answers = request.form.getlist('answer')
        if len(texts) != len(packet['confirmed']) or len(answers) != len(packet['questions']):
            abort(400, 'The review form has changed. Request a new invitation.')
        if any(not t.strip() or len(t) > 3000 for t in texts) or any(len(a) > 3000 for a in answers):
            abort(400, 'Review entries must be within 3,000 characters.')
        review.response = {'confirmed_texts': [t.strip() for t in texts],
                           'answers': [a.strip() for a in answers], 'agreed': True}
        review.status = 'Submitted'
        db.session.commit()
        return render_template('client_done.html')
    return render_template('client_review.html', token=token, title=project.project_title, packet=packet)


@collaboration.get('/projects/<int:project_id>/reviews/<int:review_id>')
@login_required
def review_response(project_id, review_id):
    project = owned(project_id)
    review = ClientReview.query.filter_by(id=review_id, project_id=project.id).first_or_404()
    return render_template('review_response.html', project=project, review=review,
                           stale=project_fingerprint(project) != review.baseline_hash)


@collaboration.post('/projects/<int:project_id>/reviews/<int:review_id>/approve')
@login_required
def approve(project_id, review_id):
    project = owned(project_id)
    review = ClientReview.query.filter_by(id=review_id, project_id=project.id).first_or_404()
    if review.status != 'Submitted' or not review.response or not review.response.get('agreed'):
        abort(409, 'This review is not ready for approval.')
    data = snapshot(project)
    if project_fingerprint(project) != review.baseline_hash:
        abort(409, 'The brief changed after the invitation. Create a new review link.')
    texts = iter(review.response['confirmed_texts'])
    for requirement in data['requirements']:
        if requirement['status'] == 'Confirmed':
            requirement['text'] = next(texts)
    for question, answer in zip(data['questions'], review.response['answers']):
        if answer:
            question['answer'] = answer
    validate_content(data, project.original_request)
    review.status = 'Approved'
    apply_content(project, data)
    flash('Client changes approved and saved.', 'success')
    return redirect(url_for('projects.view', project_id=project.id))


@collaboration.post('/projects/<int:project_id>/reviews/<int:review_id>/revoke')
@login_required
def revoke(project_id, review_id):
    project = owned(project_id)
    review = ClientReview.query.filter_by(id=review_id, project_id=project.id).first_or_404()
    review.status = 'Revoked'
    db.session.commit()
    flash('Review link revoked.', 'success')
    return redirect(url_for('projects.view', project_id=project.id))


@collaboration.get('/projects/<int:project_id>/export')
@login_required
def export(project_id):
    project = owned(project_id)
    content = dict(format='briefready-v1', title=project.project_title, client=project.client_name,
                   original=project.original_request, data=snapshot(project))
    return Response(json.dumps(content, ensure_ascii=False, indent=2), mimetype='application/json',
        headers={'Content-Disposition': f'attachment; filename=briefready-{project.id}.json'})


@collaboration.route('/import', methods=['GET', 'POST'])
@login_required
def import_project():
    if request.method == 'POST':
        try:
            file = request.files.get('project_file')
            if not file:
                raise ValueError('Choose a BriefReady JSON file.')
            payload = json.loads(file.read(256 * 1024).decode('utf-8-sig'))
            if not isinstance(payload, dict) or payload.get('format') != 'briefready-v1':
                raise ValueError('Choose a BriefReady v1 JSON export.')
            title, client_name, original = (payload.get(k) for k in ('title', 'client', 'original'))
            if not isinstance(title, str) or not title.strip() or len(title) > 120:
                raise ValueError('Invalid project title.')
            if not isinstance(client_name, str) or len(client_name) > 120:
                raise ValueError('Invalid client name.')
            if not isinstance(original, str) or not original.strip() or len(original) > 10000:
                raise ValueError('Invalid original request.')
            data = validate_content(payload.get('data'), original)
            project = Project(user_id=current_user.id, project_title=title.strip(),
                client_name=client_name.strip(), original_request=original)
            apply_content(project, data)
        except (ValueError, TypeError, KeyError, AttributeError, UnicodeError) as exc:
            db.session.rollback()
            flash(str(exc), 'error')
        else:
            flash('Project imported as a new saved brief.', 'success')
            return redirect(url_for('projects.view', project_id=project.id))
    return render_template('import.html')


@collaboration.get('/privacy')
def privacy():
    return render_template('privacy.html')
