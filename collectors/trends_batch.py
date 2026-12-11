"""Load the companion India Trends exports from a shared reporting window."""

import argparse
import hashlib
import re
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode

from collectors.trends import log_run, read_export, write_rows
from database.init_db import database_path, initialize_database, make_engine

STATE_CODES = {
    "Andaman and Nicobar Islands": "AN", "Andhra Pradesh": "AP", "Arunachal Pradesh": "AR",
    "Assam": "AS", "Bihar": "BR", "Chandigarh": "CH", "Chhattisgarh": "CG", "Delhi": "DL",
    "Dadra and Nagar Haveli": "DN", "Daman and Diu": "DD",  # Historical labels from the export.
    "Goa": "GA", "Gujarat": "GJ", "Haryana": "HR", "Himachal Pradesh": "HP",
    "Jammu & Kashmir": "JK", "Jharkhand": "JH", "Karnataka": "KA", "Kerala": "KL",
    "Lakshadweep": "LD", "Ladakh": "LA", "Madhya Pradesh": "MP", "Maharashtra": "MH",
    "Manipur": "MN", "Meghalaya": "ML", "Mizoram": "MZ", "Nagaland": "NL", "Odisha": "OD",
    "Puducherry": "PY", "Punjab": "PB", "Rajasthan": "RJ", "Sikkim": "SK", "Tamil Nadu": "TN",
    "Telangana": "TS", "Tripura": "TR", "Uttar Pradesh": "UP", "Uttarakhand": "UK", "West Bengal": "WB",
}
DATED = re.compile(r"^(.*): \((\d{2}/\d{2}/\d{4}) - (\d{2}/\d{2}/\d{4})(?:, India)?\)$")


def describe(rows):
    header = rows[1]
    if header[0] in {"Week", "Month", "Day"}:
        if any(not cell.endswith(": (India)") for cell in header[1:]):
            raise ValueError("Expected India timeline headers")
        return "time", header[0].casefold(), [cell.removesuffix(": (India)") for cell in header[1:]], None
    if header[0] == "Region":
        kind = "region-share" if any(cell.endswith("%") for row in rows[2:] for cell in row[1:]) else "state"
        labels = header[1:]
    elif len(header) == 1 and rows[2] == ["TOP"]:
        kind, labels = "related", header
        if not header[0].endswith(", India)"):
            raise ValueError("Expected India related-query export")
    else:
        raise ValueError("Unsupported companion export")
    matches = [DATED.fullmatch(label) for label in labels]
    if not matches or not all(matches):
        raise ValueError("Companion export lacks a readable date interval")
    windows = {tuple(datetime.strptime(value, "%d/%m/%Y").date() for value in match.groups()[1:])
               for match in matches}
    if len(windows) != 1:
        raise ValueError("Conflicting dates within export")
    return kind, "month", [match[1] for match in matches], windows.pop()


def import_batch(path, files, collected):
    unique = {}
    for file in files:
        data = file.read_bytes()
        fingerprint = hashlib.sha256(data).hexdigest()
        unique.setdefault(fingerprint, (file, describe(read_export(data))))
    windows = {description[3] for _, description in unique.values() if description[3]}
    if len(windows) != 1:
        raise ValueError("The batch must have one date interval confirmed by its companion headers")
    start, end = windows.pop()
    started = datetime.now(timezone.utc).isoformat()
    initialize_database(path)
    engine = make_engine(path)
    summary = {}
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            for file, (kind, frequency, keywords, _) in unique.values():
                url = "https://trends.google.com/trends/explore?" + urlencode({
                    "date": f"{start} {end}", "geo": "IN", "q": ",".join(keywords), "hl": "en",
                })
                crosswalk = ({row[0]: "IN-" + STATE_CODES[row[0]]
                              for row in read_export(file.read_bytes())[2:]}
                             if kind in {"state", "region-share"} else {})
                args = SimpleNamespace(kind=kind, frequency=frequency, keyword=keywords,
                                       start=start, end=end, collected=collected, url=url,
                                       geography="IN", crosswalk=None, crosswalk_data=crosswalk)
                count = write_rows(connection, file, args)
                log_run(connection, f"Google Trends {kind}", started, "SUCCESS", count, file.name)
                summary[file.name] = count
    except Exception as error:
        with engine.begin() as connection:
            log_run(connection, "Google Trends batch", started, "FAILED", 0, type(error).__name__)
        raise
    finally:
        engine.dispose()
    return summary, len(files) - len(unique)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--db", type=Path, default=database_path())
    parser.add_argument("--collected", type=date.fromisoformat, required=True)
    args = parser.parse_args()
    summary, duplicates = import_batch(args.db, args.files, args.collected)
    for name, count in summary.items():
        print(f"{name}: {count}")
    print(f"Total: {sum(summary.values())}. Duplicate files skipped: {duplicates}.")


if __name__ == "__main__":
    main()
