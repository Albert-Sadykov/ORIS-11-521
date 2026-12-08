import os
import sqlite3

DATABASE = "instance/movies.sqlite3"

STARTER_MOVIES = (
    (
        "Назад в будущее",
        "Школьник Марти отправляется в прошлое на машине времени.",
        "Роберт Земекис",
    ),
    (
        "Унесённые призраками",
        "Девочка Тихиро попадает в мир духов и пытается спасти родителей.",
        "Хаяо Миядзаки",
    ),
    (
        "Интерстеллар",
        "Команда исследователей отправляется в космос искать новый дом для человечества.",
        "Кристофер Нолан",
    ),
)


def connect():
    database = sqlite3.connect(DATABASE)
    database.row_factory = sqlite3.Row
    database.execute("PRAGMA foreign_keys = ON")
    return database


def init_db():
    os.makedirs("instance", exist_ok=True)
    with open("schema.sql", encoding="utf-8") as file:
        schema = file.read()

    database = connect()
    try:
        database.executescript(schema)
    finally:
        database.close()


def create_user(username, password_hash):
    database = connect()
    try:
        cursor = database.execute(
            """
            INSERT INTO users (username, password_hash) VALUES (?, ?)
            ON CONFLICT (username) DO NOTHING
            """,
            (username, password_hash),
        )
        if cursor.rowcount == 0:
            return None

        user_id = cursor.lastrowid
        for title, description, director in STARTER_MOVIES:
            _insert_movie(database, user_id, title, description, director)

        database.commit()
        return user_id
    finally:
        database.close()


def get_user(user_id):
    database = connect()
    try:
        return database.execute(
            "SELECT id, username FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    finally:
        database.close()


def get_user_for_login(username):
    database = connect()
    try:
        return database.execute(
            "SELECT id, password_hash FROM users WHERE username = ?", (username,)
        ).fetchone()
    finally:
        database.close()


def list_movies(user_id, sort="", query="", director=""):
    search = query.lower().replace("!", "!!").replace("%", "!%").replace("_", "!_")
    pattern = f"%{search}%"
    database = connect()
    try:
        database.create_function("lower", 1, str.lower)
        return database.execute(
            """
            SELECT movies.id, movies.title, movies.description, directors.name AS director
            FROM movies
            JOIN directors ON directors.id = movies.director_id
                AND directors.user_id = movies.user_id
            WHERE movies.user_id = ?
                AND (? = '' OR directors.name = ?)
                AND (
                    LOWER(movies.title) LIKE ? ESCAPE '!'
                    OR LOWER(movies.description) LIKE ? ESCAPE '!'
                )
            ORDER BY CASE WHEN ? = 'title' THEN LOWER(movies.title) END, movies.id
            """,
            (user_id, director, director, pattern, pattern, sort),
        ).fetchall()
    finally:
        database.close()


def list_directors(user_id):
    database = connect()
    try:
        return database.execute(
            """
            SELECT DISTINCT directors.name
            FROM movies
            JOIN directors ON directors.id = movies.director_id
                AND directors.user_id = movies.user_id
            WHERE movies.user_id = ?
            ORDER BY directors.name
            """,
            (user_id,),
        ).fetchall()
    finally:
        database.close()


def get_movie(user_id, movie_id):
    database = connect()
    try:
        return database.execute(
            """
            SELECT movies.id, movies.user_id, movies.title, movies.description,
                directors.name AS director
            FROM movies
            JOIN directors ON directors.id = movies.director_id
                AND directors.user_id = movies.user_id
            WHERE movies.user_id = ? AND movies.id = ?
            """,
            (user_id, str(movie_id)),
        ).fetchone()
    finally:
        database.close()


def movie_exists(movie_id):
    database = connect()
    try:
        movie = database.execute(
            "SELECT id FROM movies WHERE id = ?", (str(movie_id),)
        ).fetchone()
        return movie is not None
    finally:
        database.close()


def _get_or_create_director(database, user_id, name):
    database.execute(
        """
        INSERT INTO directors (user_id, name) VALUES (?, ?)
        ON CONFLICT (user_id, name) DO NOTHING
        """,
        (user_id, name),
    )
    return database.execute(
        "SELECT id FROM directors WHERE user_id = ? AND name = ?",
        (user_id, name),
    ).fetchone()["id"]


def _insert_movie(database, user_id, title, description, director):
    director_id = _get_or_create_director(database, user_id, director)
    database.execute(
        "INSERT INTO movies (user_id, director_id, title, description) VALUES (?, ?, ?, ?)",
        (user_id, director_id, title, description),
    )


def create_movie(user_id, title, description, director):
    database = connect()
    try:
        _insert_movie(database, user_id, title, description, director)
        database.commit()
    finally:
        database.close()


def update_movie(user_id, movie_id, title, description, director):
    database = connect()
    try:
        director_id = _get_or_create_director(database, user_id, director)
        cursor = database.execute(
            """
            UPDATE movies SET title = ?, description = ?, director_id = ?
            WHERE user_id = ? AND id = ?
            """,
            (title, description, director_id, user_id, str(movie_id)),
        )
        if not cursor.rowcount:
            database.rollback()
            return False
        database.commit()
        return True
    finally:
        database.close()


def delete_movie(user_id, movie_id):
    database = connect()
    try:
        cursor = database.execute(
            "DELETE FROM movies WHERE user_id = ? AND id = ?", (user_id, str(movie_id))
        )
        database.commit()
        return cursor.rowcount == 1
    finally:
        database.close()
