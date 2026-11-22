# Telegramm бот для нахождения интересных мест в Москве 

##  Установка и запуск (Windows)
Создайте .venv c помощью командной строки(cmd) или PowerShell в папке вашего проекта

```bash
python -m venv .venv
```

Или если у вас несколько версий Python:

```bash
python3 -m venv .venv
```
------
Активируйте окружение
 
В командной строке (cmd):
```bash
.venv\Scripts\activate.bat
```
В PowerShell:
```bash
.venv\Scripts\Activate.ps1
```

-----
Склонируйте репозиторий и установите зависимости
```bash
git clone https://github.com/SpectatorRus/Telegramm_bot.git
cd Telegramm_bot
pip install -r requirements.txt
```
-----
Запустите main.py
```bash
python main.py
```

## Функционал
Выводит топ 10 мест из статического файла places.json, порядок в файле не влияет на положение в рейтинге(при чтении рейтинг собирается по полю rating в порядке убывания)

Может вывести случайное место из топ 10(можно изменить в файлах)

Выводит помощь по командам
