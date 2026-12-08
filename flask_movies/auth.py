from flask import current_app, session

import db


def current_user_id():
    user_id = session.get("user_id")
    if user_id is None:
        return None

    user = db.get_user(user_id)
    if user is None:
        session.clear()
        return None

    if session.get("username") != user["username"]:
        session["username"] = user["username"]
    return user_id


def start_session(user_id, username):
    session.clear()
    session["user_id"] = user_id
    session["username"] = username
    current_app.session_interface.regenerate(session)
