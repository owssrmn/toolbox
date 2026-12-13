#!/usr/bin/env python3

import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from datetime import date
from pathlib import Path

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".jpe", ".jfif", ".jp2", ".png", ".apng", ".gif", ".webp",
    ".avif", ".heic", ".heif", ".jxl", ".tif", ".tiff", ".bmp", ".ico", ".svg",
    ".svgz", ".pbm", ".pgm", ".ppm", ".pnm", ".pam", ".tga", ".dng", ".cr2",
    ".cr3", ".nef", ".arw", ".raf", ".orf", ".rw2",
}
EXIF_DATE = "EXIF:DateTimeOriginal"
CALENDAR_IN_NAME = re.compile(
    r"(?<![0-9])(?P<year>[0-9]{4})(?P<separator>[-_.]?)"
    r"(?P<month>[0-9]{2})(?P=separator)(?P<day>[0-9]{2})"
    r"(?:[0-9]{6}(?:[0-9]{3})?)?(?![0-9])"
)
EPOCH_IN_NAME = re.compile(r"(?<![0-9])(?:[1-9][0-9]{12}|[1-9][0-9]{9})(?![0-9])")


def image_batches(root, on_error):
    batch = {}
    batch_bytes = 0
    for directory, _, filenames in os.walk(root, onerror=on_error):
        for name in filenames:
            if os.path.splitext(name)[1].lower() not in IMAGE_EXTENSIONS:
                continue
            path = os.path.join(directory, name)
            try:
                info = os.lstat(path)
            except OSError as error:
                on_error(error)
                continue
            if not stat.S_ISREG(info.st_mode):
                continue

            path_bytes = len(os.fsencode(path)) + 1
            if batch_bytes + path_bytes > 64 * 1024:
                yield batch
                batch = {}
                batch_bytes = 0
            batch[path] = info.st_mtime_ns // 1_000_000_000
            batch_bytes += path_bytes

    if batch:
        yield batch


def exif_dates(exiftool, paths):
    command = [exiftool, "-config", "", "-q", "-json", "-G", f"-{EXIF_DATE}", "--"]
    result = subprocess.run([*command, *paths], stdout=subprocess.PIPE, encoding="utf-8")
    if result.returncode and not result.stdout:
        raise RuntimeError(f"ExifTool завершился с кодом {result.returncode} без результата")

    dates = {}
    for metadata in json.loads(result.stdout or "[]"):
        recorded_date = metadata.get(EXIF_DATE)
        if not isinstance(recorded_date, str):
            continue
        try:
            dates[metadata["SourceFile"]] = date.fromisoformat(recorded_date[:10].replace(":", "-"))
        except ValueError:
            continue
    return dates


def date_from_name(name):
    for match in CALENDAR_IN_NAME.finditer(name):
        try:
            return date(int(match["year"]), int(match["month"]), int(match["day"]))
        except ValueError:
            continue

    for match in EPOCH_IN_NAME.finditer(name):
        seconds = int(match[0])
        if len(match[0]) == 13:
            seconds //= 1000
        try:
            return date.fromtimestamp(seconds)
        except (OverflowError, OSError, ValueError):
            continue
    return None


def main():
    parser = argparse.ArgumentParser(
        description="Найти изображения по дате и показать относительные пути по дням.",
        epilog=(
            "Формат дат ГГГГ-ММ-ДД, обе границы включены. Для поиска за один день укажи его дважды. "
            "EXF — EXIF DateTimeOriginal, NTS — дата в имени, MTM — время изменения файла (mtime). "
            "В именах распознаются календарные даты и Unix timestamps. "
            "Требуется ExifTool."
        ),
    )
    parser.add_argument("root", metavar="КАТАЛОГ", type=Path)
    parser.add_argument("start", metavar="ДАТА_ОТ", type=date.fromisoformat)
    parser.add_argument("end", metavar="ДАТА_ДО", type=date.fromisoformat)
    args = parser.parse_args()
    if args.start > args.end:
        parser.error("ДАТА_ОТ должна быть раньше ДАТЫ_ДО или совпадать с ней")

    root = args.root.resolve()
    if not root.is_dir():
        parser.exit(1, f"Каталог недоступен: {args.root}\n")
    exiftool = shutil.which("exiftool")
    if exiftool is None:
        parser.exit(1, "Нужен ExifTool. В Debian/Ubuntu: sudo apt install libimage-exiftool-perl\n")

    exit_code = 0
    matches = []

    def report_error(error):
        nonlocal exit_code
        print(error, file=sys.stderr)
        exit_code = 1

    for batch in image_batches(root, report_error):
        try:
            exif = exif_dates(exiftool, batch)
        except (OSError, RuntimeError, ValueError) as error:
            report_error(error)
            exif = {}

        for path, mtime in batch.items():
            taken = exif.get(path)
            if taken is not None:
                source = "EXF"
            else:
                taken = date_from_name(os.path.basename(path))
                if taken is not None:
                    source = "NTS"
                else:
                    taken = date.fromtimestamp(mtime)
                    source = "MTM"

            if args.start <= taken <= args.end:
                matches.append((taken, os.path.relpath(path, root), source))

    last_day = None
    for day, path, source in sorted(matches):
        if day != last_day:
            print(f"----- {day} -----")
            last_day = day
        print(f"{source} {path}")

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
