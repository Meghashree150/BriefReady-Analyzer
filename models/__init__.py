from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


def now():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=now, nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Project(db.Model):
    __tablename__ = 'projects'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    project_title = db.Column(db.String(120), nullable=False)
    client_name = db.Column(db.String(120), default='', nullable=False)
    original_request = db.Column(db.Text, nullable=False)
    pending_request = db.Column(db.Text, nullable=True)
    summary = db.Column(db.Text, nullable=False, default='')
    created_at = db.Column(db.DateTime(timezone=True), default=now, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=now, onupdate=now, nullable=False)
    requirements = db.relationship('Requirement', cascade='all, delete-orphan', order_by='Requirement.id')
    questions = db.relationship('Question', cascade='all, delete-orphan', order_by='Question.id')
    deliverables = db.relationship('Deliverable', cascade='all, delete-orphan', order_by='Deliverable.id')
    updates = db.relationship('BriefUpdate', cascade='all, delete-orphan', order_by='BriefUpdate.id')


class Requirement(db.Model):
    __tablename__ = 'requirements'
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False, index=True)
    requirement_text = db.Column(db.Text, nullable=False)
    requirement_type = db.Column(db.String(40), nullable=False)
    source_text = db.Column(db.Text, nullable=False, default='')
    status = db.Column(db.String(20), nullable=False)


class Question(db.Model):
    __tablename__ = 'clarification_questions'
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False, index=True)
    question_text = db.Column(db.Text, nullable=False)
    answer = db.Column(db.Text, default='', nullable=False)
    status = db.Column(db.String(20), default='Pending', nullable=False)


class Deliverable(db.Model):
    __tablename__ = 'deliverables'
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False, index=True)
    deliverable_name = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text, default='', nullable=False)
    is_completed = db.Column(db.Boolean, default=False, nullable=False)


class BriefUpdate(db.Model):
    __tablename__ = 'brief_updates'
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False, index=True)
    updated_content = db.Column(db.JSON, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=now, nullable=False)


class ClientReview(db.Model):
    __tablename__ = 'client_reviews'
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False, index=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    baseline_hash = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(20), default='Pending', nullable=False)
    response = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=now, nullable=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    project = db.relationship('Project', backref=db.backref('client_reviews', cascade='all, delete-orphan'))


class AnalysisJob(db.Model):
    __tablename__ = 'analysis_jobs'
    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    project_id = db.Column(db.Integer, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=True)
    title = db.Column(db.String(120), nullable=False)
    client = db.Column(db.String(120), default='', nullable=False)
    original = db.Column(db.Text, nullable=False)
    provider = db.Column(db.String(20), nullable=False)
    baseline_hash = db.Column(db.String(64), nullable=True)
    stage = db.Column(db.String(30), default='Queued', nullable=False)
    result = db.Column(db.JSON, nullable=True)
    readiness = db.Column(db.Integer, nullable=True)
    error = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=now, nullable=False)

