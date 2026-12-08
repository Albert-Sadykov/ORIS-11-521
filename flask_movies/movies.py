from flask import request

FORM_FIELDS = (
    ("title", "название фильма", 200),
    ("description", "описание фильма", 5000),
    ("director", "имя режиссёра", 120),
)


def read_movie_form():
    values = {}
    errors = []
    for field, label, limit in FORM_FIELDS:
        value = request.form.get(field, "").strip()
        if not value:
            errors.append(f"Введите {label}.")
        elif len(value) > limit:
            errors.append(f"Сократите {label} до {limit} символов.")
        elif "\x00" in value:
            errors.append(f"Проверьте {label}. Поле содержит недопустимый символ.")
        values[field] = value
    return values, errors
