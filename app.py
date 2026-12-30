import os
import secrets
from pathlib import Path
from flask import Flask, abort, request, session, jsonify
from flask_login import LoginManager
from flask_migrate import Migrate
from config import Config, BASE
from models import db, User

login_manager = LoginManager()
migrate = Migrate()


def create_app(test_config=None):
    app = Flask(__name__, instance_path=str(BASE / 'instance'))
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)
    if os.getenv('APP_ENV') == 'production' and app.config['SQLALCHEMY_DATABASE_URI'].startswith('sqlite'):
        raise RuntimeError('Set DATABASE_URL to a PostgreSQL connection in production.')
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    if not app.config['SECRET_KEY']:
        if os.getenv('APP_ENV') == 'production':
            raise RuntimeError('Set FLASK_SECRET_KEY in your hosting secrets.')
        keyfile = Path(app.instance_path) / 'session.key'
        try:
            with keyfile.open('x', encoding='utf-8') as stream:
                stream.write(secrets.token_hex(32))
        except FileExistsError:
            pass
        app.config['SECRET_KEY'] = keyfile.read_text(encoding='utf-8').strip()
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to open your workspace.'

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except (ValueError, TypeError):
            return None

    @app.before_request
    def csrf_protection():
        if request.endpoint in ('static', 'health'):
            return
        if 'csrf' not in session:
            session['csrf'] = secrets.token_urlsafe(32)
        if request.method == 'POST':
            token = request.form.get('csrf', '')
            if not secrets.compare_digest(token, session['csrf']):
                abort(400, 'Your session expired. Reload the page and try again.')

    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Content-Security-Policy'] = ("default-src 'self'; style-src 'self'; "
            "script-src 'self'; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'; base-uri 'self'")
        if request.endpoint != 'static':
            response.headers['Cache-Control'] = 'no-store'
        return response

    @app.get('/health')
    def health():
        return jsonify(status='ok')

    from routes.auth import auth
    from routes.projects import projects
    from routes.main import main
    from routes.analysis_jobs import jobs
    from routes.collaboration import collaboration
    from services.providers import PROVIDERS, configured, PROMPT

    @app.context_processor
    def provider_options():
        return dict(providers=PROVIDERS, configured=configured, referral_prompt=PROMPT)

    app.register_blueprint(main)
    app.register_blueprint(auth)
    app.register_blueprint(projects)
    app.register_blueprint(jobs)
    app.register_blueprint(collaboration)

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    @app.errorhandler(409)
    def error_page(error):
        from flask import render_template
        return render_template('error.html', code=error.code, message=error.description), error.code

    return app


if __name__ == '__main__':
    from waitress import serve
    serve(create_app(), host='0.0.0.0', port=int(os.getenv('PORT', '5000')))

