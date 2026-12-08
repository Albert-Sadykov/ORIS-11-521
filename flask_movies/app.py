from cachelib.file import FileSystemCache
from flask import Flask, abort, redirect, render_template, request, session, url_for
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash

import auth
import db
import movies

app = Flask(__name__)
db.init_db()

app.config["SESSION_TYPE"] = "cachelib"
app.config["SESSION_CACHELIB"] = FileSystemCache("instance/sessions")
app.config["SESSION_COOKIE_NAME"] = "movie_session"
Session(app)


@app.route("/register", methods=["GET", "POST"])
def register():
    if auth.current_user_id() is not None:
        return redirect(url_for("index"))

    if request.method == "POST":
        submitted = request.form.get("username", "")
        username = submitted.strip().lower()
        password = request.form.get("password", "")

        errors = []
        if not 3 <= len(username) <= 32:
            errors.append("Имя пользователя должно содержать от 3 до 32 символов.")
        if not 8 <= len(password) <= 128 or not password.strip():
            errors.append("Введите пароль длиной от 8 до 128 символов.")
        if errors:
            return render_template(
                "auth.html", register=True, username=submitted, errors=errors
            ), 400

        user_id = db.create_user(username, generate_password_hash(password))
        if user_id is None:
            return render_template(
                "auth.html",
                register=True,
                username=submitted,
                errors=["Это имя пользователя уже занято."],
            ), 409

        auth.start_session(user_id, username)
        return redirect(url_for("index"))

    return render_template("auth.html", register=True)


@app.route("/login", methods=["GET", "POST"])
def login():
    if auth.current_user_id() is not None:
        return redirect(url_for("index"))

    if request.method == "POST":
        submitted = request.form.get("username", "")
        username = submitted.strip().lower()
        password = request.form.get("password", "")
        user = db.get_user_for_login(username)
        if (
            user is None
            or not 1 <= len(password) <= 128
            or not check_password_hash(user["password_hash"], password)
        ):
            return render_template(
                "auth.html",
                register=False,
                username=submitted,
                errors=["Неверное имя пользователя или пароль."],
            ), 401

        auth.start_session(user["id"], username)
        return redirect(url_for("index"))

    return render_template("auth.html", register=False)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def index():
    user_id = auth.current_user_id()
    if user_id is None:
        return redirect(url_for("login"))

    query = request.args.get("q", "").strip()
    sort = request.args.get("sort", "")
    selected_director = request.args.get("director", "")
    films = db.list_movies(user_id, sort, query, selected_director)
    directors = db.list_directors(user_id)
    return render_template(
        "index.html",
        movies=films,
        query=query,
        sort=sort,
        directors=directors,
        selected_director=selected_director,
    )


def abort_movie_access(movie_id):
    if db.movie_exists(movie_id):
        abort(403, description="Нет доступа к этому фильму.")
    abort(404, description="Фильм не найден.")


@app.route("/movies/<int:movie_id>")
def detail(movie_id):
    user_id = auth.current_user_id()
    if user_id is None:
        return redirect(url_for("login"))

    movie = db.get_movie(user_id, movie_id)
    if movie is None:
        abort_movie_access(movie_id)
    return render_template("detail.html", movie=movie)


@app.route("/movies/add", methods=["GET", "POST"])
def add_movie():
    user_id = auth.current_user_id()
    if user_id is None:
        return redirect(url_for("login"))

    if request.method == "POST":
        values, errors = movies.read_movie_form()
        if errors:
            return render_template("add.html", form=request.form, errors=errors), 400

        db.create_movie(user_id, **values)
        return redirect(url_for("index"))

    return render_template("add.html", form={})


@app.route("/movies/<int:movie_id>/edit", methods=["GET", "POST"])
def edit_movie(movie_id):
    user_id = auth.current_user_id()
    if user_id is None:
        return redirect(url_for("login"))

    movie = db.get_movie(user_id, movie_id)
    if movie is None:
        abort_movie_access(movie_id)

    if request.method == "POST":
        values, errors = movies.read_movie_form()
        if errors:
            return render_template(
                "edit.html", movie=movie, form=request.form, errors=errors
            ), 400

        if not db.update_movie(user_id, movie_id, **values):
            abort_movie_access(movie_id)
        return redirect(url_for("detail", movie_id=movie["id"]))

    return render_template("edit.html", movie=movie, form=movie)


@app.route("/movies/<int:movie_id>/delete", methods=["POST"])
@app.route("/movies/<int:movie_id>", methods=["DELETE"], endpoint="delete_movie_api")
def delete_movie(movie_id):
    user_id = auth.current_user_id()
    if user_id is None:
        return redirect(url_for("login"))

    if not db.delete_movie(user_id, movie_id):
        abort_movie_access(movie_id)
    if request.method == "DELETE":
        return "", 204
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run()
