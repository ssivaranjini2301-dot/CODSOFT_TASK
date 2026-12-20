
import os
from flask import Flask, render_template, request, redirect, url_for, send_from_directory, abort
from werkzeug.utils import secure_filename
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from supabase import create_client
from dotenv import load_dotenv

app = Flask(__name__)
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
app.secret_key = "cloud_storage_secret_key"

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
class User(UserMixin):
    def __init__(self, id):
        self.id = id

users = {
    "admin": generate_password_hash("admin123")
}

@login_manager.user_loader
def load_user(user_id):
    if user_id in users:
        return User(user_id)
    return None

UPLOAD_FOLDER = "uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "txt", "docx"}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        if username in users and check_password_hash(users[username], password):
            login_user(User(username))
            return redirect(url_for("home"))

        return "Invalid username or password"

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

@app.route("/")
@login_required
def home():
    try:
        result = supabase.storage.from_("cloud-files").list()
        files = [item["name"] for item in result]
        return render_template("index.html", files=files)

    except Exception as e:
        return f"Unable to load files: {e}"

@app.route("/upload", methods=["POST"])
@login_required
def upload_file():
    if "file" not in request.files:
        return "No file selected"

    file = request.files["file"]

    if file.filename == "":
        return "No file selected"

    if not allowed_file(file.filename):
        return "File type not allowed"

    filename = secure_filename(file.filename)

    if not filename:
        return "Invalid filename"

    try:
        supabase.storage.from_("cloud-files").upload(
            path=filename,
            file=file.read(),
            file_options={
                "content-type": file.mimetype,
                "upsert": "true"
            }
        )
        return redirect(url_for("home"))

    except Exception as e:
        return f"Upload failed: {e}"

@app.route("/view/<filename>")
@login_required
def view_file(filename):
    safe_name = secure_filename(filename)

    if not safe_name or safe_name != filename:
        abort(404)

    try:
        result = supabase.storage.from_("cloud-files").create_signed_url(
            safe_name, 3600
        )

        signed_url = result.get("signedURL") or result.get("signedUrl")

        if not signed_url:
            return "Unable to create view link"

        return redirect(signed_url)

    except Exception as e:
        return f"View failed: {e}"
    

@app.route("/download/<filename>")
@login_required
def download_file(filename):
    safe_name = secure_filename(filename)

    if not safe_name or safe_name != filename:
        abort(404)

    try:
        result = supabase.storage.from_("cloud-files").download(safe_name)

        from flask import send_file
        from io import BytesIO

        return send_file(
            BytesIO(result),
            as_attachment=True,
            download_name=safe_name
        )

    except Exception as e:
        return f"Download failed: {e}"

@app.route("/delete/<filename>", methods=["POST"])
@login_required
def delete_file(filename):
    safe_name = secure_filename(filename)

    if not safe_name or safe_name != filename:
        abort(404)

    try:
        supabase.storage.from_("cloud-files").remove([safe_name])
        return redirect(url_for("home"))

    except Exception as e:
        return f"Delete failed: {e}"

if __name__ == "__main__":
    app.run(debug=True)

