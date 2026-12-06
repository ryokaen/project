"""Поиск и подсчёт данных профилей."""

from functools import reduce


def filter_by_sensitivity(profiles, minimum, maximum):
    """Оставить профили, у которых sensitivity входит в диапазон."""
    matching_profiles = filter(
        lambda item: minimum <= float(item[1]["sensitivity"]) <= maximum,
        profiles.items(),
    )
    return dict(matching_profiles)


def transform_profile_rows(profiles):
    """Собрать короткую сводку по каждому профилю."""
    rows = map(
        lambda item: {
            "name": item[0],
            "sensitivity": float(item[1]["sensitivity"]),
            "bind_count": len(item[1]["binds"]),
            "extra_count": len(item[1]["extras"]),
            "bind_keys": sorted(item[1]["binds"]),
        },
        profiles.items(),
    )
    return sorted(rows, key=lambda row: row["name"].lower())


def aggregate_profiles(profiles):
    """Посчитать профили, бинды, дополнительные команды и среднюю sensitivity."""
    profile_count = len(profiles)

    # reduce берёт очередной профиль и прибавляет число его биндов к total.
    bind_count = reduce(
        lambda total, profile: total + len(profile["binds"]),
        profiles.values(),
        0,
    )

    extra_count = reduce(
        lambda total, profile: total + len(profile["extras"]),
        profiles.values(),
        0,
    )

    sensitivity_sum = reduce(
        lambda total, profile: total + float(profile["sensitivity"]),
        profiles.values(),
        0.0,
    )

    if profile_count == 0:
        average_sensitivity = 0
    else:
        average_sensitivity = sensitivity_sum / profile_count

    return {
        "profiles": profile_count,
        "binds": bind_count,
        "extras": extra_count,
        "average_sensitivity": average_sensitivity,
    }


def transformed_commands(profiles):
    """Собрать бинды и дополнительные команды в один список."""
    commands = []
    for profile_name, profile in profiles.items():
        for key, command in profile["binds"].items():
            commands.append((profile_name, "bind " + key, command))
        for command in profile["extras"]:
            commands.append((profile_name, "extra", command))

    commands.sort(key=lambda row: (row[0].lower(), row[1].lower(), row[2].lower()))
    return commands
