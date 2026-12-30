import re
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy.exc import IntegrityError
from models import db, User

auth = Blueprint('auth', __name__)


def after_auth():
    target = request.args.get('next', '')
    if target.startswith('/') and not target.startswith('//') and chr(92) not in target and not any(ord(c) < 32 for c in target):
        return redirect(target)
    return redirect(url_for('projects.new') if request.args.get('draft') == '1' else url_for('main.dashboard'))


@auth.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    if request.method == 'POST':
        name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        if not name or len(name) > 120 or len(email) > 254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
            flash('Enter a valid name and email.', 'error')
        elif not 8 <= len(password) <= 128 or password != request.form.get('confirm_password'):
            flash('Use 8–128 characters and confirm the same password.', 'error')
        elif User.query.filter_by(email=email).first():
            flash('An account with that email already exists.', 'error')
        else:
            user = User(full_name=name, email=email)
            user.set_password(password)
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash('An account with that email already exists.', 'error')
            else:
                session.clear()
                login_user(user)
                return after_auth()
    return render_template('auth.html', register=True)


@auth.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()[:254]
        password = request.form.get('password', '')
        user = User.query.filter_by(email=email).first()
        if user and len(password) <= 128 and user.check_password(password):
            session.clear()
            login_user(user)
            return after_auth()
        flash('Email or password is incorrect.', 'error')
    return render_template('auth.html', register=False)


@auth.post('/logout')
@login_required
def logout():
    logout_user()
    session.clear()
    return redirect(url_for('main.index'))


@auth.route('/settings', methods=['GET', 'POST'])
@login_required
def settings():
    if request.method == 'POST':
        name = request.form.get('full_name', '').strip()
        if not name or len(name) > 120:
            flash('Enter a name up to 120 characters.', 'error')
        else:
            current_user.full_name = name
            db.session.commit()
            flash('Profile updated.', 'success')
            return redirect(url_for('auth.settings'))
    return render_template('settings.html')

