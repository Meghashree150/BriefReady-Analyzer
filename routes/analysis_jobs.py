from datetime import timedelta, timezone
import json
from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from models import db, AnalysisJob, now
from routes.projects import owned, signer
from services.projects import snapshot
from services.providers import PROVIDERS, configured
from services.analysis import validate_content
from services.jobs import enqueue, project_fingerprint

jobs = Blueprint('jobs', __name__)


@jobs.post('/analysis/import-ai')
@login_required
def import_ai():
    title = request.form.get('title', '').strip()
    client = request.form.get('client', '').strip()
    original = request.form.get('original', '')
    try:
        if not title or len(title) > 120 or len(client) > 120 or not original.strip() or len(original) > 10000:
            raise ValueError('Enter a valid title and original request first.')
        response = request.form.get('ai_response', '')
        if not response or len(response) > 60000:
            raise ValueError('Paste a JSON response within 60,000 characters.')
        data = validate_content(json.loads(response), original)
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        from flask import flash
        flash(str(exc), 'error')
        return render_template('new.html', title=title, client=client, original=original,
                               ai_response=request.form.get('ai_response', '')[:60000]), 400
    token = signer().dumps(dict(user_id=current_user.id, title=title, client=client, original=original))
    return render_template('review.html', data=data, original=original, title=title,
                           client=client, draft=token, provider='Imported AI response')


@jobs.post('/analysis/start')
@login_required
def start():
    project_id = request.form.get('project_id', type=int)
    baseline = None
    if project_id:
        project = owned(project_id)
        title, client = project.project_title, project.client_name
        original = project.pending_request if request.form.get('use_pending') == 'yes' and project.pending_request else project.original_request
        baseline = project_fingerprint(project)
    else:
        title = request.form.get('title', '').strip()
        client = request.form.get('client', '').strip()
        original = request.form.get('original', '')
    provider = request.form.get('provider', 'local')
    error = None
    if not title or len(title) > 120 or len(client) > 120 or not original.strip() or len(original) > 10000:
        error = 'Enter a valid title and request.'
    elif provider not in PROVIDERS or not configured(provider):
        error = 'Choose an available provider.'
    elif provider != 'local' and request.form.get('consent') != 'yes':
        error = 'Consent is required to send the request to the selected provider.'
    if error:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return jsonify(error=error), 400
        abort(400, error)
    job_id = enqueue(current_app._get_current_object(), current_user.id, title, client, original,
                     provider, project_id, baseline)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify(status_url=url_for('jobs.status', job_id=job_id))
    return redirect(url_for('jobs.result', job_id=job_id))


def owned_job(job_id):
    job = AnalysisJob.query.filter_by(id=job_id, user_id=current_user.id).first()
    if not job:
        abort(404)
    created = job.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    if job.stage not in ('Complete', 'Failed') and now() - created > timedelta(minutes=5):
        job.stage, job.error = 'Failed', 'The analysis was interrupted. Please start a new analysis.'
        db.session.commit()
    return job


@jobs.get('/analysis/<job_id>/status')
@login_required
def status(job_id):
    job = owned_job(job_id)
    return jsonify(stage=job.stage, error=job.error,
                   result_url=url_for('jobs.result', job_id=job.id) if job.stage == 'Complete' else None)


@jobs.get('/analysis/<job_id>')
@login_required
def result(job_id):
    job = owned_job(job_id)
    if job.stage == 'Failed':
        return render_template('job_wait.html', job=job), 400
    if job.stage != 'Complete':
        return render_template('job_wait.html', job=job)
    project = owned(job.project_id) if job.project_id else None
    token = signer().dumps(dict(user_id=current_user.id, title=job.title, client=job.client,
        original=job.original, project_id=job.project_id, baseline=job.baseline_hash))
    return render_template('review.html', data=job.result, original=job.original, title=job.title,
        client=job.client, draft=token, project=project, readiness=job.readiness, provider=PROVIDERS[job.provider])
