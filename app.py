import re
from functools import wraps

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from models import Admin, Post, db

app = Flask(__name__)
app.secret_key = "dev-secret-key-change-in-production"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///blog.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db.init_app(app)


# --- Helpers ---


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)

    return decorated


def generate_slug(title, exclude_id=None):
    slug = re.sub(r"[^a-z0-9\s-]", "", title.lower().strip())
    slug = re.sub(r"[\s-]+", "-", slug).strip("-")
    original_slug = slug
    counter = 2
    while True:
        existing = Post.query.filter_by(slug=slug).first()
        if not existing or (exclude_id and existing.id == exclude_id):
            break
        slug = f"{original_slug}-{counter}"
        counter += 1
    return slug


# --- Public routes ---


@app.route("/")
def index():
    posts = Post.query.order_by(Post.created_at.desc()).all()
    return render_template("index.html", posts=posts)


@app.route("/post/<slug>")
def show_post(slug):
    post = Post.query.filter_by(slug=slug).first_or_404()
    return render_template("post.html", post=post)


# --- Admin routes ---


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        admin = Admin.query.filter_by(username=username).first()
        if admin and check_password_hash(admin.password_hash, password):
            session["admin_logged_in"] = True
            return redirect(url_for("admin_dashboard"))
        flash("Invalid credentials.", "error")
    return render_template("admin/login.html")


@app.route("/admin/logout")
def admin_logout():
    session.pop("admin_logged_in", None)
    return redirect(url_for("index"))


@app.route("/admin")
@login_required
def admin_dashboard():
    posts = Post.query.order_by(Post.created_at.desc()).all()
    return render_template("admin/dashboard.html", posts=posts)


@app.route("/admin/post/new", methods=["GET", "POST"])
@login_required
def admin_new_post():
    if request.method == "POST":
        title = request.form["title"].strip()
        content = request.form["content"]
        excerpt = request.form["excerpt"].strip()
        slug = generate_slug(title)
        post = Post(title=title, slug=slug, content=content, excerpt=excerpt)
        db.session.add(post)
        db.session.commit()
        flash("Post created.", "success")
        return redirect(url_for("admin_dashboard"))
    return render_template("admin/edit_post.html", post=None)


@app.route("/admin/post/<int:id>/edit", methods=["GET", "POST"])
@login_required
def admin_edit_post(id):
    post = Post.query.get_or_404(id)
    if request.method == "POST":
        post.title = request.form["title"].strip()
        post.content = request.form["content"]
        post.excerpt = request.form["excerpt"].strip()
        db.session.commit()
        flash("Post updated.", "success")
        return redirect(url_for("admin_dashboard"))
    return render_template("admin/edit_post.html", post=post)


@app.route("/admin/post/<int:id>/delete", methods=["POST"])
@login_required
def admin_delete_post(id):
    post = Post.query.get_or_404(id)
    db.session.delete(post)
    db.session.commit()
    flash("Post deleted.", "success")
    return redirect(url_for("admin_dashboard"))


# --- DB initialization ---


def init_db():
    with app.app_context():
        db.create_all()
        if not Admin.query.first():
            admin = Admin(
                username="admin",
                password_hash=generate_password_hash("change-me-now"),
            )
            db.session.add(admin)
            db.session.commit()


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
