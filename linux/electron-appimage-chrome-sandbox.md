# Electron AppImage на Ubuntu падает с ошибкой `chrome-sandbox`

## Симптом

Приложение на Electron (например, Outline Manager) сразу завершается при запуске AppImage. В терминале появляется `FATAL` из `setuid_sandbox_host.cc`. В сообщении сказано, что `/tmp/.mount_…/chrome-sandbox` должен принадлежать `root` и иметь режим `4755`. Следом может появиться `Trace/breakpoint trap` (`SIGTRAP`).

Chromium умеет изолировать процессы через непривилегированные пользовательские пространства имён (`userns`) или с помощью запасного setuid-хелпера `chrome-sandbox`. Начиная с Ubuntu 24.04 AppArmor по умолчанию ограничивает использование `userns`. Если Chromium переходит к запасному варианту, хелпер внутри временного FUSE-монта AppImage не может получить setuid-привилегии. Монтирование доступно только для чтения и использует `nosuid`, поэтому `chown` и `chmod` для пути из ошибки не помогут.

## Диагностика

Запусти приложение обычным пользователем и сразу посмотри настройки и журнал ядра. Здесь и далее путь к исходному AppImage приведён для примера.

```bash
"$HOME/Load/Outline-Manager.AppImage"
sysctl kernel.apparmor_restrict_unprivileged_userns
sudo journalctl -k -b --since '2 min ago' | rg -i 'apparmor|userns|outline|trap'
```

- `kernel.apparmor_restrict_unprivileged_userns = 1` означает, что ограничение включено.
- Запись `apparmor="DENIED"` с `userns_create` или `profile="unprivileged_userns"` от процесса приложения указывает на причину. Сопоставь имя процесса и время запуска.
- Если в журнале только `trap`, он подтверждает аварийное завершение. При включённом ограничении проверь гипотезу запуском с профилем ниже. Если профиль не помог, проверь свежую ошибку из терминала и настройки `sysctl -e kernel.unprivileged_userns_clone user.max_user_namespaces`.

## Исправление

Разреши `userns` профилем AppArmor для одного приложения. Профиль привязан к пути, поэтому положи доверенный AppImage в каталог под управлением `root`. Пользователи, запускающие приложение, не должны иметь возможность подменить файл по этому пути.

```bash
sudo install -D -o root -g root -m 0755 \
    "$HOME/Load/Outline-Manager.AppImage" \
    /opt/outline-manager/Outline-Manager.AppImage

sudo tee /etc/apparmor.d/outline-manager-appimage >/dev/null <<'EOF'
abi <abi/4.0>,
include <tunables/global>

profile outline-manager-appimage /opt/outline-manager/Outline-Manager.AppImage flags=(unconfined) {
    userns,
}
EOF

sudo apparmor_parser -r /etc/apparmor.d/outline-manager-appimage &&
    /opt/outline-manager/Outline-Manager.AppImage
```

Для другого приложения замени путь и имя профиля в командах. Запускай приложение из `/opt` от обычного пользователя. Если оно открывается без дополнительных флагов, профиль устранил проблему с запуском. `--no-sandbox` отключает песочницу Chromium, а `kernel.apparmor_restrict_unprivileged_userns=0` снимает ограничение для всей системы.

### Обновление AppImage в `/opt`

Автообновление может скачать новую версию и затем получить `EACCES` при `unlink` установленного файла. Закрой приложение и установи скачанный AppImage через `sudo install`, сохранив прежний путь. Возьми путь к скачанному файлу из журнала обновления. В примере указан путь, который использовал Outline Manager.

```bash
sudo install -o root -g root -m 0755 \
    "$HOME/.cache/@outlineserver_manager-updater/pending/Outline-Manager-x86_64.AppImage" \
    /opt/outline-manager/Outline-Manager.AppImage
```

При замене файла по прежнему пути перезагрузка профиля не нужна.

- [Ubuntu 24.04 LTS release notes — Unprivileged user namespace restrictions](https://documentation.ubuntu.com/release-notes/24.04/)
- [Chromium — AppArmor User Namespace Restrictions](https://chromium.googlesource.com/chromium/src/+/main/docs/security/apparmor-userns-restrictions.md)
- [AppImage — Architecture](https://docs.appimage.org/reference/architecture.html)
