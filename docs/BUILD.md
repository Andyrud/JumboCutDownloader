# Запуск и сборка для Windows x64

Для разработки используйте Python 3.13 x64. Команды PowerShell выполняются в корне репозитория.

## Окружение

~~~powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
~~~

Для запуска из исходников добавьте [FFmpeg](https://ffmpeg.org/download.html) и [Deno](https://github.com/denoland/deno/releases) в PATH или положите ffmpeg.exe и deno.exe рядом с main.py. В v1.4 использованы FFmpeg 7.1 и Deno 2.9.8.

~~~powershell
.\.venv\Scripts\python.exe main.py
~~~

## Онлайн-установщик

Установите [Inno Setup](https://jrsoftware.org/isinfo.php) 6.7.3 с русской локализацией и добавьте папку с ISCC.exe в PATH. Для сборки инсталлятора локальные копии ffmpeg.exe и deno.exe не требуются.

~~~powershell
.\.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm Online.spec
ISCC.exe Setup.iss
~~~

Результат сборки находится в **dist/JumboCutDownloader-1.4-Setup.exe**. Промежуточный EXE в dist/JumboCutDownloader рассчитан на запуск после установки зависимостей.

Online.spec анализирует импорты yt-dlp, затем исключает его код и EJS из сборки. Setup.iss скачивает пакеты при установке и проверяет SHA-256. При смене версий обновите адреса и контрольные суммы в Setup.iss, а также зависимости в requirements.txt.

## Проверка

1. Установите приложение в отдельную папку, запустите и проверьте читаемость списков.
2. Загрузите в кэш тестовое видео длительностью от 22 секунд с частотой 25 кадров/с.
3. Экспортируйте интервал 13–21 с отдельно и через список катов. Ожидается 8 секунд, 200 кадров.
4. Повторите экспорт без звука и проверьте отсутствие аудиодорожки.

Не добавляйте в коммиты config.json, файлы cookies, журналы и содержимое папки dist.
