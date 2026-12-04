# Часы в правом верхнем углу экрана блокировки KDE Plasma

[lockscreen-clock-top-right.patch](lockscreen-clock-top-right.patch) переносит часы вправо вверх и выравнивает время и дату по правому краю. Часы показываются, когда в настройках экрана блокировки включён их постоянный показ.

## Установка

Из корня репозитория укажи QML-файл используемой оболочки Plasma. В примере указан стандартный путь для `org.kde.plasma.desktop`. Команды сначала проверят применимость патча, затем сохранят резервную копию и применят его.

```sh
ui=/usr/share/plasma/shells/org.kde.plasma.desktop/contents/lockscreen/LockScreenUi.qml
patch_file=kde/lockscreen/lockscreen-clock-top-right.patch

patch --dry-run --forward --fuzz=0 -- "$ui" < "$patch_file" &&
    sudo cp -a -- "$ui" "$ui.before-clock-patch" &&
    sudo patch --forward --fuzz=0 -- "$ui" < "$patch_file"
```

Проверка применения прошла на штатных файлах Plasma 6.6.0, 6.7.0 и 6.8.0. Если блок `Clock` уже менялся вручную, для установки возьми штатный QML из той же версии пакета. После установки заблокируй экран и проверь расположение часов. Системное обновление может заменить QML. В этом случае снова начни с проверки применимости патча.

## Откат

В том же сеансе оболочки, где задана переменная `ui`, восстанови резервную копию.

```sh
sudo cp -a -- "$ui.before-clock-patch" "$ui"
```

[LockScreenUi.qml](LockScreenUi.qml) и [LockScreenUi.qml.new](LockScreenUi.qml.new) — два примера ручной правки. [lockscreen.diff](lockscreen.diff) — короткий фрагмент с переносом часов. Для установки используй полный патч из инструкции выше.
