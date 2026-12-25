# Sakura: сайт и оверлей

## Как устроено
GitHub Pages (docs/index.html) -> Supabase Edge Function (вход Steam, друзья, лидерборд) -> база Supabase и OpenDota.
Оверлей -> та же функция. Файлы Steam не используются.

## 1. GitHub Pages
Создайте репозиторий, загрузите все файлы. Settings -> Pages -> Deploy from a branch -> main, папка /docs.
Адрес сайта: https://ЛОГИН.github.io/РЕПОЗИТОРИЙ/

## 2. Supabase (supabase.com, бесплатный план)
1. New project.
2. SQL Editor: вставьте supabase/schema.sql и нажмите Run.
3. Edge Functions -> создайте функцию с именем api, вставьте supabase/index.ts, Deploy.
4. В настройках функции ОТКЛЮЧИТЕ проверку JWT (Verify JWT).
5. Secrets функции: SITE_URL = адрес сайта (со слэшем в конце), SECRET = длинная случайная строка (40+ символов).
   SECRET никому не показывайте и не кладите в репозиторий.

## 3. Впишите адреса
docs/index.html: API и EXE. overlay/overlay.py: API.

## 4. Сборка exe (на Windows)
    cd overlay
    py -m pip install pillow pyinstaller
    py -m PyInstaller --onefile --windowed --name SakuraOverlay overlay.py
GitHub -> Releases -> Draft a new release -> прикрепите dist/SakuraOverlay.exe -> Publish.
Кнопка «Скачать оверлей» начнёт работать.

## 5. Как пользоваться
- Войдите на сайте через Steam, один раз введите MMR.
- Друзья: друг входит на сайт и присылает свой ID, вы добавляете его.
- Лидерборд: (победы - поражения) x 25 за 7 дней среди вошедших. Ручной MMR не учитывается, чтобы его нельзя было накрутить.
  Данные пользователя обновляются, когда у него открыт сайт или оверлей.
- Оверлей: введите ID с сайта. Правая кнопка мыши - настройки, левой можно перетаскивать.
- В Dota 2 включите «Общедоступную историю матчей» и режим «Оконный без рамки».

## Ограничения
Точный MMR Steam и OpenDota не отдают: ±25 это оценка. Бесплатный проект Supabase при долгом простое приостанавливается.
