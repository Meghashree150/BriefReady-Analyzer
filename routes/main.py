from flask import Blueprint, render_template
from flask_login import current_user, login_required
from models import Project

main = Blueprint('main', __name__)


@main.get('/')
def home():
    return render_template('home.html')


@main.get('/menu')
def menu():
    return render_template('menu.html')


@main.get('/dashboard')
@login_required
def dashboard():
    projects = Project.query.filter_by(user_id=current_user.id).order_by(Project.updated_at.desc()).all()
    stats = dict(projects=len(projects), briefs=len(projects),
                 pending=sum(q.status == 'Pending' for p in projects for q in p.questions),
                 completed=sum(d.is_completed for p in projects for d in p.deliverables))
    return render_template('dashboard.html', projects=projects[:5], stats=stats)

