import csv
import json

ALLOWED_NAME_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
ALLOWED_KEY_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_"
ALLOWED_COMMAND_CHARS = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_+-./ *"=;,'


def export_json(profiles, file_path):
    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(profiles, file, ensure_ascii=False, indent=4)


def export_csv(profiles, file_path):
    columns = ["name", "sensitivity", "binds", "extras"]

    with open(file_path, "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()

        for name, profile in profiles.items():
            writer.writerow({
                "name": name,
                "sensitivity": profile["sensitivity"],
                "binds": json.dumps(profile["binds"], ensure_ascii=False),
                "extras": json.dumps(profile["extras"], ensure_ascii=False),
            })


def check_command(command):
    if not isinstance(command, str) or not command.strip():
        return "команда пустая"
    if "\n" in command or "\r" in command:
        return "команда должна быть в одной строке"

    for symbol in command.strip():
        if symbol not in ALLOWED_COMMAND_CHARS:
            return "в команде есть недопустимый символ"

    if command.count('"') % 2 != 0:
        return "в команде неверно расставлены кавычки"

    return None


def check_profile(name, profile):
    if not isinstance(name, str) or len(name) < 2 or len(name) > 32:
        return None, "имя профиля должно содержать 2–32 символа"

    for letter in name:
        if letter not in ALLOWED_NAME_CHARS:
            return None, "в имени профиля есть недопустимый символ"

    if not isinstance(profile, dict):
        return None, "данные профиля должны быть объектом"

    try:
        sensitivity = float(profile["sensitivity"])
    except (KeyError, TypeError, ValueError):
        return None, "неверное значение sensitivity"

    if not 0.1 <= sensitivity <= 10.0:
        return None, "sensitivity должна быть от 0.1 до 10.0"

    binds = profile.get("binds", {})
    extras = profile.get("extras", [])

    if not isinstance(binds, dict):
        return None, "binds должны быть объектом"
    if not isinstance(extras, list):
        return None, "extras должны быть списком"

    for key, command in binds.items():
        if not isinstance(key, str) or len(key) < 1 or len(key) > 24:
            return None, "в бинде неверное имя клавиши"
        for letter in key:
            if letter not in ALLOWED_KEY_CHARS:
                return None, "в имени клавиши есть недопустимый символ"

        error = check_command(command)
        if error:
            return None, f"команда бинда: {error}"

    for command in extras:
        error = check_command(command)
        if error:
            return None, f"дополнительная команда: {error}"

    return {
        "sensitivity": sensitivity,
        "binds": binds,
        "extras": extras,
    }, None


def import_json(file_path):
    try:
        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)
    except OSError as error:
        return {}, [f"Не удалось открыть файл: {error}"]
    except json.JSONDecodeError as error:
        return {}, [f"Ошибка JSON в строке {error.lineno}: {error.msg}"]

    if not isinstance(data, dict):
        return {}, ["В JSON должен быть объект с профилями."]

    profiles = {}
    errors = []

    for name, profile in data.items():
        clean_profile, error = check_profile(name, profile)
        if error:
            errors.append(f"Профиль {name}: {error}")
        else:
            profiles[name] = clean_profile

    return profiles, errors


def import_csv(file_path):
    try:
        with open(file_path, "r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)

            required_columns = ["name", "sensitivity", "binds", "extras"]
            if reader.fieldnames is None:
                return {}, ["CSV-файл пустой."]

            for column in required_columns:
                if column not in reader.fieldnames:
                    return {}, [f"В CSV-файле нет столбца {column}."]

            profiles = {}
            errors = []

            for line_number, row in enumerate(reader, start=2):
                try:
                    profile = {
                        "sensitivity": float(row["sensitivity"]),
                        "binds": json.loads(row["binds"]),
                        "extras": json.loads(row["extras"]),
                    }
                except (TypeError, ValueError):
                    errors.append(f"Строка {line_number}: неверные данные профиля.")
                    continue

                name = row["name"]
                clean_profile, error = check_profile(name, profile)
                if error:
                    errors.append(f"Строка {line_number}: {error}")
                elif name in profiles:
                    errors.append(f"Строка {line_number}: профиль {name} повторяется.")
                else:
                    profiles[name] = clean_profile

            return profiles, errors
    except OSError as error:
        return {}, [f"Не удалось открыть файл: {error}"]
