import re
from pathlib import Path

from .analytics import aggregate_profiles, filter_by_sensitivity, transform_profile_rows, transformed_commands
from .db import (
    DatabaseUnavailable,
    add_extra_command_db,
    create_profile_db,
    delete_profile_db,
    init_db,
    load_profiles_db,
    update_sensitivity_db,
    upsert_bind_db,
)
from .io_profiles import export_csv, export_json, import_csv, import_json

ROOT = Path(__file__).resolve().parent.parent
EXPORTS_DIR = ROOT / "exports"
PROFILE_RE = re.compile(r"^[A-Za-z0-9_-]{2,32}$")
KEY_RE = re.compile(r"^[A-Za-z0-9_]{1,24}$")
COMMAND_RE = re.compile(r'^[A-Za-z0-9_+\-./ *"=;,]+$')


def validate_profile_name(name):
    return bool(name and PROFILE_RE.fullmatch(name))


def validate_sensitivity(value):
    try:
        number = float(str(value).strip().replace(",", "."))
        return 0.1 <= number <= 10.0
    except (ValueError, TypeError):
        return False


def validate_key(key):
    return bool(key and KEY_RE.fullmatch(key))


def validate_command(cmd):
    cleaned = cmd.strip()
    if not cleaned:
        return False, "Команда пустая."
    if "\n" in cleaned or "\r" in cleaned:
        return False, "Команда должна быть на одной строке."
    if not COMMAND_RE.fullmatch(cleaned):
        return False, "Недопустимые символы в команде."
    if cleaned.count('"') % 2:
        return False, "Нечётное число кавычек."
    return True, "OK"


def escape_cfg(value):
    return value.replace("\\", "\\\\").replace('"', '\\"')


def build_cfg(name, profile):
    sensitivity = float(profile.get("sensitivity", 2.0))
    binds = profile.get("binds", {})
    extras = profile.get("extras", [])
    lines = [f"// CS2 config: {name}", f"sensitivity {sensitivity:g}", "", "// Binds"]
    for key in sorted(binds):
        lines.append(f'bind "{escape_cfg(key)}" "{escape_cfg(binds[key])}"')
    if extras:
        lines.append("")
        lines.append("// Extra commands")
        for command in extras:
            lines.append(command)
    lines.append("")
    lines.append("host_writeconfig")
    return "\n".join(lines) + "\n"


def validate_cfg_text(cfg_text):
    errors = []
    lines = cfg_text.splitlines()
    if not lines:
        return ["Конфиг пуст."]
    has_sensitivity = False
    has_writeconfig = False
    for index, raw in enumerate(lines, start=1):
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        if line.lower() == "host_writeconfig":
            has_writeconfig = True
        elif line.lower().startswith("sensitivity"):
            parts = line.split(maxsplit=1)
            if len(parts) != 2 or not validate_sensitivity(parts[1]):
                errors.append(f"Строка {index}: неверная sensitivity -> {line}")
            else:
                has_sensitivity = True
        elif line.lower().startswith("bind "):
            if line.count('"') < 4 or line.count('"') % 2:
                errors.append(f"Строка {index}: проблема с кавычками в bind -> {line}")
        else:
            ok, reason = validate_command(line)
            if not ok:
                errors.append(f"Строка {index}: {reason} -> {line}")
    if not has_sensitivity:
        errors.append("Нет команды sensitivity.")
    if not has_writeconfig:
        errors.append("Нет команды host_writeconfig.")
    return errors


def search_profiles(profiles, query):
    needle = query.strip().lower()
    if not needle:
        return []

    found = []
    for name, profile in profiles.items():
        matches = []
        if needle in name.lower():
            matches.append(f"Профиль: {name}")
        for key, command in profile.get("binds", {}).items():
            if needle in key.lower() or needle in command.lower():
                matches.append(f'Бинд: {key} → {command}')
        for command in profile.get("extras", []):
            if needle in command.lower():
                matches.append(f"Команда: {command}")
        if matches:
            found.append((name, profile, matches))
    return sorted(found, key=lambda item: item[0].lower())


def sorted_profiles(profiles, sort_by):
    if sort_by == "sensitivity":
        return sorted(profiles.items(), key=lambda item: (float(item[1]["sensitivity"]), item[0].lower()))
    if sort_by == "binds":
        return sorted(profiles.items(), key=lambda item: (len(item[1]["binds"]), item[0].lower()))
    return sorted(profiles.items(), key=lambda item: item[0].lower())

def run_cli():
    init_db()
    profiles = load_profiles_db()
    active = None
    if profiles:
        active = sorted(profiles.keys())[0]
    first_iteration = True
    menu = (
        "1. Создать/выбрать профиль", "2. Список профилей", "3. Добавить бинд", "4. Добавить доп. команду",
        "5. Задать sensitivity", "6. Просмотреть .cfg", "7. Валидатор .cfg", "8. Сохранить .cfg",
        "9. Поиск", "10. Сортировка профилей", "11. Бинды активного профиля по клавише",
        "12. Фильтр по sensitivity", "13. Сводная статистика (reduce)", "14. Преобразованный список (map)",
        "15. Экспорт профилей в JSON", "16. Экспорт профилей в CSV",
        "17. Импорт профилей из JSON", "18. Импорт профилей из CSV",
        "19. Удалить профиль",
        "0. Выход",
    )
    while True:
        if not first_iteration:
            try:
                input("\nНажми Enter, чтобы открыть меню снова...")
            except (EOFError, KeyboardInterrupt):
                print()
                return
        first_iteration = False
        print(f"\n=== Профили: {', '.join(sorted(profiles)) or 'нет'} | Активный: {active or 'нет'} ===")
        print("\n".join(menu))
        try:
            choice = input("Выбор: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if choice == "0":
            return
        if choice == "1":
            name = input("Имя профиля: ").strip()
            if not validate_profile_name(name):
                print("Имя: 2–32 символа; латинские буквы, цифры, _ или -.")
                continue
            if name not in profiles:
                create_profile_db(name, 2.0)
                profiles = load_profiles_db()
            active = name
            continue
        if choice == "2":
            if not profiles:
                print("Профилей пока нет.")
            for name, profile in sorted_profiles(profiles, "name"):
                mark = " [активный]" if name == active else ""
                print(
                    f"  - {name}{mark}: sens {profile['sensitivity']:g}, "
                    f"биндов {len(profile['binds'])}, доп. {len(profile['extras'])}"
                )
            continue
        if choice == "9":
            query = input("Искать по имени профиля, клавише или команде: ").strip()
            results = search_profiles(profiles, query)
            if not query:
                print("Введите текст для поиска.")
            elif not results:
                print("Совпадений не найдено.")
            else:
                for name, profile, matches in results:
                    print(f"\n{name} (sens {profile['sensitivity']:g})")
                    for match in matches:
                        print(f"  - {match}")
            continue
        if choice == "10":
            print("Сортировать: 1 — имя, 2 — sensitivity, 3 — количество биндов")
            mode = input("Выбор: ").strip()
            key = {"1": "name", "2": "sensitivity", "3": "binds"}.get(mode)
            if key is None:
                print("Неверный вариант сортировки.")
            elif not profiles:
                print("Профилей пока нет.")
            else:
                for name, profile in sorted_profiles(profiles, key):
                    mark = " [активный]" if name == active else ""
                    print(f"  - {name}{mark}: sens {profile['sensitivity']:g}, биндов {len(profile['binds'])}")
            continue
        if choice == "11":
            if not active or active not in profiles:
                print("Сначала создайте или выберите профиль.")
            elif not profiles[active].get("binds"):
                print("В активном профиле пока нет биндов.")
            else:
                for key, command in sorted(profiles[active]["binds"].items(), key=lambda item: item[0].lower()):
                    print(f"  {key} → {command}")
            continue
        if choice == "12":
            minimum = input("Минимальная sensitivity (0.1–10.0): ").strip()
            maximum = input("Максимальная sensitivity (0.1–10.0): ").strip()
            if not validate_sensitivity(minimum) or not validate_sensitivity(maximum):
                print("Оба значения должны быть от 0.1 до 10.0.")
            else:
                low, high = float(minimum.replace(",", ".")), float(maximum.replace(",", "."))
                if low > high:
                    print("Минимум не может быть больше максимума.")
                else:
                    selected = filter_by_sensitivity(profiles, low, high)
                    if not selected:
                        print("В этом диапазоне профилей нет.")
                    else:
                        for name, profile in sorted_profiles(selected, "sensitivity"):
                            print(f"  {name}: sensitivity {profile['sensitivity']:g}")
            continue
        if choice == "13":
            stats = aggregate_profiles(profiles)
            print(f"Профилей: {stats['profiles']}")
            print(f"Биндов: {stats['binds']}")
            print(f"Дополнительных команд: {stats['extras']}")
            print(f"Средняя sensitivity: {stats['average_sensitivity']:.3f}")
            continue
        if choice == "14":
            rows = transform_profile_rows(profiles)
            if not rows:
                print("Профилей пока нет.")
            for row in rows:
                keys = ", ".join(row["bind_keys"]) or "—"
                print(
                    f"{row['name']}: sens={row['sensitivity']:g}, "
                    f"биндов={row['bind_count']}, доп.={row['extra_count']}, "
                    f"клавиши=[{keys}]"
                )
            commands = transformed_commands(profiles)
            if commands:
                print("\nПреобразованный список команд:")
                for profile_name, kind, command in commands:
                    print(f"  {profile_name} | {kind} | {command}")
            continue
        if choice in {"15", "16"}:
            if not profiles:
                print("Профилей пока нет.")
                continue

            try:
                EXPORTS_DIR.mkdir(exist_ok=True)
                if choice == "15":
                    file_path = EXPORTS_DIR / "profiles.json"
                    export_json(profiles, file_path)
                else:
                    file_path = EXPORTS_DIR / "profiles.csv"
                    export_csv(profiles, file_path)
                print(f"Профили сохранены в файл: {file_path}")
            except OSError as error:
                print(f"Не удалось сохранить файл: {error}")
            continue
        if choice in {"17", "18"}:
            file_name = input("Путь к JSON или CSV файлу: ").strip()
            if not file_name:
                print("Путь к файлу не указан.")
                continue

            file_path = Path(file_name).expanduser()
            if choice == "17":
                imported_profiles, errors = import_json(file_path)
            else:
                imported_profiles, errors = import_csv(file_path)

            added = 0
            for name, profile in imported_profiles.items():
                saved = create_profile_db(
                    name,
                    profile["sensitivity"],
                    profile["binds"],
                    profile["extras"],
                )
                if saved:
                    added += 1
                else:
                    errors.append(f"Профиль {name} уже есть, поэтому он пропущен.")

            profiles = load_profiles_db()
            print(f"Добавлено профилей: {added}")
            for error in errors:
                print(f"  - {error}")
            continue
        if choice == "19":
            if not profiles:
                print("Профилей пока нет.")
                continue

            name = input("Имя профиля для удаления: ").strip()
            if name not in profiles:
                print("Профиль не найден.")
                continue

            answer = input(f"Удалить профиль {name}? (д/н): ").strip().lower()
            if answer not in ("д", "да", "y", "yes"):
                print("Удаление отменено.")
                continue

            if delete_profile_db(name):
                profiles = load_profiles_db()
                if active == name:
                    active = None
                    if profiles:
                        active = sorted(profiles.keys())[0]
                print(f"Профиль {name} удалён.")
            else:
                print("Профиль не найден.")
            continue
        if choice not in {"3", "4", "5", "6", "7", "8"}:
            print("Неверный пункт.")
            continue
        if not active or active not in profiles:
            print("Сначала создайте или выберите профиль.")
            continue
        if choice == "3":
            key = input("Клавиша: ").strip().lower()
            command = input("Команда: ").strip()
            valid, reason = validate_command(command)
            if not validate_key(key) or not valid:
                print(f"Ошибка: {reason if not valid else 'некорректная клавиша'}.")
            elif upsert_bind_db(active, key, command):
                profiles = load_profiles_db()
                print("Бинд сохранён в PostgreSQL.")
            else:
                print("Профиль не найден.")
        elif choice == "4":
            command = input("Команда CS2: ").strip()
            valid, reason = validate_command(command)
            if not valid:
                print(f"Ошибка: {reason}")
            elif add_extra_command_db(active, command):
                profiles = load_profiles_db()
                print("Команда сохранена в PostgreSQL.")
            else:
                print("Профиль не найден.")
        elif choice == "5":
            raw = input("Sensitivity (0.1–10.0): ").strip()
            if not validate_sensitivity(raw):
                print("Число должно быть от 0.1 до 10.0.")
            elif update_sensitivity_db(active, float(raw.replace(",", "."))):
                profiles = load_profiles_db()
                print("Sensitivity сохранена в PostgreSQL.")
            else:
                print("Профиль не найден.")
        elif choice in {"6", "7", "8"}:
            cfg = build_cfg(active, profiles[active])
            errors = validate_cfg_text(cfg)
            if choice == "6":
                print("\n" + cfg)
            elif choice == "7":
                if errors:
                    print("Найдены проблемы:")
                    for error in errors:
                        print(f"  - {error}")
                else:
                    print("Валидация пройдена: ошибок нет.")
            else:
                if errors:
                    print("Валидатор нашёл замечания:")
                    for error in errors:
                        print(f"  - {error}")
                    answer = input("Всё равно сохранить? (д/н): ").strip().lower()
                    if answer not in ("д", "да", "y", "yes"):
                        continue
                EXPORTS_DIR.mkdir(exist_ok=True)
                destination = EXPORTS_DIR / f"{active}.cfg"
                destination.write_text(cfg, encoding="utf-8")
                print(f"Сохранено: {destination}")


def main():
    try:
        run_cli()
    except DatabaseUnavailable as exc:
        raise SystemExit(f"Ошибка PostgreSQL: {exc}")
