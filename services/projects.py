from models import db, Project, Requirement, Question, Deliverable, BriefUpdate, now


def snapshot(project):
    return dict(summary=project.summary,
        requirements=[dict(text=r.requirement_text, kind=r.requirement_type, status=r.status, quote=r.source_text) for r in project.requirements],
        questions=[dict(text=q.question_text, answer=q.answer, status=q.status) for q in project.questions],
        deliverables=[dict(name=d.deliverable_name, description=d.description, completed=d.is_completed) for d in project.deliverables])


def apply_content(project, data):
    project.summary = data['summary']
    project.requirements = [Requirement(requirement_text=r['text'], requirement_type=r['kind'],
        status=r['status'], source_text=r.get('quote', '') if r['status'] != 'Missing' else '') for r in data['requirements']]
    project.questions = [Question(question_text=q['text'], answer=q.get('answer', ''),
        status='Answered' if q.get('answer', '').strip() else 'Pending') for q in data['questions']]
    project.deliverables = [Deliverable(deliverable_name=d['name'], description=d.get('description', ''),
        is_completed=bool(d.get('completed'))) for d in data['deliverables']]
    project.updated_at = now()
    project.updates.append(BriefUpdate(updated_content=data))
    db.session.add(project)
    db.session.commit()

