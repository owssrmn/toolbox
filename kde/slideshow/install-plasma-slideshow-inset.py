#!/usr/bin/env python3
"""Install a local copy of Plasma's slideshow with a top inset."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


STOCK_ID = "org.kde.slideshow"
PLUGIN_ID = "local.wallpaper.slideshow.inset"
PACKAGE_TYPE = "Plasma/Wallpaper"
PACKAGE_ROOT = Path("plasma/wallpapers")


def stock_package():
    data_dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    for data_dir in data_dirs.split(os.pathsep):
        candidate = Path(data_dir) / PACKAGE_ROOT / STOCK_ID
        if Path(data_dir).is_absolute() and (candidate / "metadata.json").is_file():
            return candidate
    raise ValueError(f"Не найден установленный {STOCK_ID}. Укажи каталог через --source.")


def prepare_package(source, package, top_pixels):
    # Follow symlinks so edits apply to the copied files, including on distributions that share QML files.
    shutil.copytree(source, package)
    metadata_file = package / "metadata.json"
    metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
    plugin = metadata["KPlugin"]
    if plugin["Id"] != STOCK_ID or metadata["KPackageStructure"] != PACKAGE_TYPE:
        raise ValueError(f"Ожидался штатный модуль {STOCK_ID}: {source}")
    for key in list(plugin):
        if key.startswith("Name["):
            del plugin[key]
    plugin["Id"] = PLUGIN_ID
    plugin["Name"] = "Slideshow with top inset"
    plugin["Name[ru]"] = "Слайд-шоу с отступом сверху"
    metadata_file.write_text(json.dumps(metadata, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")

    ui = package / "contents/ui"
    main_file = ui / "main.qml"
    config_file = ui / "config.qml"
    main = main_file.read_text(encoding="utf-8")
    config = config_file.read_text(encoding="utf-8")
    view = "    ImageStackView {\n        id: imageView\n        anchors.fill: parent\n"
    target_size = "Qt.size(root.width * Screen.devicePixelRatio, root.height * Screen.devicePixelRatio)"
    if main.count(view) != 1 or main.count(target_size) != 1 or STOCK_ID not in config:
        raise ValueError("В этой версии Plasma изменилась разметка штатного слайд-шоу.")

    strip = """    Rectangle {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: imageView.anchors.topMargin
        color: root.configuration.Color
    }

"""
    margin = f"{top_pixels} / (Screen.devicePixelRatio || 1)"
    view_with_inset = (
        strip + view
        + f"        anchors.topMargin: Math.min({margin}, Math.max(0, root.height - 1))\n"
        + "        clip: true\n"
    )
    main = main.replace(view, view_with_inset).replace(
        target_size, target_size.replace("root.", "imageView.")
    )
    main_file.write_text(main.replace(STOCK_ID, PLUGIN_ID), encoding="utf-8")
    config_file.write_text(config.replace(STOCK_ID, PLUGIN_ID), encoding="utf-8")

    settings_file = package / "contents/config/main.xml"
    settings = settings_file.read_text(encoding="utf-8")
    # Qt Quick Image.PreserveAspectFit is 1. Keep all existing positioning options in the dialog.
    settings, count = re.subn(
        r'(<entry name="FillMode" type="int">[^<]*(?:<label>[^<]*</label>\s*)?<default>)\d+(</default>)',
        r"\g<1>1\2", settings,
    )
    if count != 1:
        raise ValueError("В этой версии Plasma изменился параметр FillMode.")
    settings_file.write_text(settings, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top-pixels", type=int, default=48, help="отступ в физических пикселях (по умолчанию 48)")
    parser.add_argument("--source", type=Path, help="путь к установленному штатному слайд-шоу")
    args = parser.parse_args()
    if args.top_pixels < 0:
        parser.error("--top-pixels должен быть неотрицательным")

    user_data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    installed = user_data / PACKAGE_ROOT / PLUGIN_ID
    action = "--upgrade" if installed.exists() else "--install"
    with TemporaryDirectory(prefix="plasma-slideshow-inset-") as temp_dir:
        package = Path(temp_dir) / PLUGIN_ID
        prepare_package(args.source or stock_package(), package, args.top_pixels)
        subprocess.run(["kpackagetool6", "--type", PACKAGE_TYPE, action, str(package)], check=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(f"Установка не выполнена: {error}")
