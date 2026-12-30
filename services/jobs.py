"""Persisted progress for extraction, source verification and readiness scoring."""
import hashlib
import json
import secrets
from datetime import timedelta, timezone
from threading import Thread
from models import db, AnalysisJob, now
from services.providers import analyse_with_provider
from services.analysis import validate_content


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def project_fingerprint(project):
    from services.projects import snapshot
    return fingerprint({'original': project.original_request, 'brief': snapshot(project)})


def readiness(data):
    confirmed = sum(r['status'] == 'Confirmed' for r in data['requirements'])
    open_items = sum(r['status'] in ('Unclear', 'Missing') for r in data['requirements'])
    return round(100 * confirmed / (confirmed + open_items)) if confirmed + open_items else 0


def run_job(app, job_id):
    with app.app_context():
        job = db.session.get(AnalysisJob, job_id)
        if not job:
            return
        try:
            job.stage = 'Extracting statements'
            db.session.commit()
            result = analyse_with_provider(job.original, job.provider, consent=True)
            job.stage = 'Verifying quotes'
            db.session.commit()
            validate_content(result, job.original)
            job.stage = 'Scoring readiness'
            db.session.commit()
            job.readiness = readiness(result)
            job.result = result
            job.stage = 'Complete'
            db.session.commit()
        except Exception:
            db.session.rollback()
            job = db.session.get(AnalysisJob, job_id)
            if job:
                job.stage = 'Failed'
                job.error = 'Analysis failed. Check provider configuration or try local analysis.'
                db.session.commit()


def enqueue(app, user_id, title, client, original, provider, project_id=None, baseline=None):
    # Temporary analysis inputs are removed on subsequent jobs after 24 hours.
    db.session.query(AnalysisJob).filter(AnalysisJob.created_at < now() - timedelta(hours=24)).delete()
    job = AnalysisJob(id=secrets.token_urlsafe(32), user_id=user_id, title=title, client=client,
                      original=original, provider=provider, project_id=project_id, baseline_hash=baseline)
    db.session.add(job)
    db.session.commit()
    Thread(target=run_job, args=(app, job.id), daemon=True).start()
    return job.id
