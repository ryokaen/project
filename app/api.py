from flask import Flask, Response, jsonify, render_template, request

from .db import (
    DatabaseUnavailable,
    create_profile_db,
    delete_profile_db,
    get_profile_db,
    load_profiles_db,
    update_profile_db,
)
from .io_profiles import check_profile
from .main import build_cfg, validate_cfg_text

app = Flask(__name__)


@app.route("/")
def home():
    return render_template("index.html")


@app.errorhandler(DatabaseUnavailable)
def database_error(error):
    return jsonify({"error": str(error)}), 503


@app.route("/api/profiles", methods=["GET"])
def get_profiles():
    profiles = load_profiles_db()
    return jsonify(profiles), 200


@app.route("/api/profiles/<name>", methods=["GET"])
def get_profile(name):
    profile = get_profile_db(name)
    if profile is None:
        return jsonify({"error": "Профиль не найден."}), 404

    return jsonify({
        "name": name,
        "sensitivity": profile["sensitivity"],
        "binds": profile["binds"],
        "extras": profile["extras"],
    }), 200


@app.route("/api/profiles", methods=["POST"])
def create_profile():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Нужно отправить JSON-объект."}), 400

    name = data.get("name")
    profile_data = {
        "sensitivity": data.get("sensitivity", 2.0),
        "binds": data.get("binds", {}),
        "extras": data.get("extras", []),
    }
    profile, error = check_profile(name, profile_data)
    if error:
        return jsonify({"error": error}), 400

    created = create_profile_db(
        name,
        profile["sensitivity"],
        profile["binds"],
        profile["extras"],
    )
    if not created:
        return jsonify({"error": "Профиль с таким именем уже существует."}), 409

    return jsonify({
        "name": name,
        "sensitivity": profile["sensitivity"],
        "binds": profile["binds"],
        "extras": profile["extras"],
    }), 201


@app.route("/api/profiles/<name>", methods=["PUT"])
def update_profile(name):
    current_profile = get_profile_db(name)
    if current_profile is None:
        return jsonify({"error": "Профиль не найден."}), 404

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Нужно отправить JSON-объект."}), 400

    profile_data = {
        "sensitivity": data.get("sensitivity", current_profile["sensitivity"]),
        "binds": data.get("binds", current_profile["binds"]),
        "extras": data.get("extras", current_profile["extras"]),
    }
    profile, error = check_profile(name, profile_data)
    if error:
        return jsonify({"error": error}), 400

    updated = update_profile_db(
        name,
        profile["sensitivity"],
        profile["binds"],
        profile["extras"],
    )
    if not updated:
        return jsonify({"error": "Профиль не найден."}), 404

    return jsonify({
        "name": name,
        "sensitivity": profile["sensitivity"],
        "binds": profile["binds"],
        "extras": profile["extras"],
    }), 200


@app.route("/api/profiles/<name>", methods=["DELETE"])
def delete_profile(name):
    deleted = delete_profile_db(name)
    if not deleted:
        return jsonify({"error": "Профиль не найден."}), 404

    return jsonify({"message": "Профиль удалён."}), 200


@app.route("/api/profiles/<name>/cfg", methods=["GET"])
def download_cfg(name):
    profile = get_profile_db(name)
    if profile is None:
        return jsonify({"error": "Профиль не найден."}), 404

    cfg_text = build_cfg(name, profile)
    errors = validate_cfg_text(cfg_text)
    if errors:
        return jsonify({"error": "Конфиг содержит ошибки.", "details": errors}), 400

    return Response(
        cfg_text,
        mimetype="text/plain",
        headers={"Content-Disposition": f'attachment; filename="{name}.cfg"'},
    )
