import csv
import json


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
