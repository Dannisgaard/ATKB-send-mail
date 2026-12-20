# Start debugserver this way: FLASK_DEBUG=1 python -m flask run

import os

from flask import Flask, redirect, url_for, flash, render_template, request
from flask_login import current_user, login_required, logout_user
from .config import Config
from .models import db, login_manager
from .oauth import blueprint
from .cli import create_db
from .views.home import home_blueprint
from .views.mail import mail_blueprint
from .views.person import person_blueprint
from .views.lister import lister_blueprint

app = Flask(__name__, static_url_path="/static")
app.config.from_object(Config)
app.register_blueprint(home_blueprint)
app.register_blueprint(blueprint, url_prefix="/login")
app.register_blueprint(mail_blueprint, url_prefix="/mail")
app.register_blueprint(person_blueprint, url_prefix="/person")
app.register_blueprint(lister_blueprint, url_prefix="/lister")
app.cli.add_command(create_db)
db.init_app(app)
login_manager.init_app(app)

# Every page needs a logged-in user, except the home page (it shows the login
# link), the Google login flow and static files. Who may log in is limited by
# allowed_users in oauth.py.
PUBLIC_ENDPOINTS = {"home.home", "static"}
PUBLIC_BLUEPRINTS = {"google"}


@app.context_processor
def inject_static_version():
    # The version changes when a static file changes, so browsers fetch the new
    # file after a deploy instead of running a cached copy (Flask caches 12 hours).
    def static_version(filename):
        return str(int(os.path.getmtime(os.path.join(app.static_folder, filename))))

    return {"static_version": static_version}


@app.before_request
def require_login():
    if request.endpoint is None:
        return None  # unknown URL: let Flask answer with 404
    if request.endpoint in PUBLIC_ENDPOINTS or request.blueprint in PUBLIC_BLUEPRINTS:
        return None
    if not current_user.is_authenticated:
        return login_manager.unauthorized()
    return None


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Du er nu logget ud!")
    return redirect(url_for("home.home"))
