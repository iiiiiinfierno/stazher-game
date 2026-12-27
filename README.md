# Стажёр

Игра для изучения английского, A1–C1: от стажёра на съёмках до шоураннера. Статическая страница: открывается как мини-приложение Telegram или в браузере.

1. GitHub Pages: Settings → Pages → Deploy from a branch → `main`, папка `/ (root)`.
2. @BotFather: `/newbot`, затем `/newapp`, указать адрес страницы.
3. Лобби: проект Firebase, включить Realtime Database и Authentication → Anonymous, вставить правила из `firebase-rules.json`, вписать адрес базы и ключ веб-приложения в `config.js`.

Токен бота в репозиторий не добавлять: игре он не нужен.
