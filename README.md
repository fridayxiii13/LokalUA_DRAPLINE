# LokalUA — інструментарій локалізації RPG Maker (EN → UA)

Набір Python-скриптів для перекладу RPG Maker гри DRAPLINE з англійської на українську мову з використанням Translation Memory (TM).

## Структура проєкту

- `extractor.py` — `TranslationExtractor`: витягує діалоги з подій RPG Maker (команди 401/402) за тегами `\LANG[1]...\LANGEND`.
- `plugin_extractor.py` — `PluginExtractor`: витягує текст із JS-плагінів за тими ж тегами.
- `plugin_injector.py` — `PluginInjector`: повертає переклади в JS-плагіни, створює блоки `\LANG[2]`.
- `injector_3.py` — інжектор для основних файлів даних гри.
- `editor_gui.py` — `TranslationEditor`: GUI на CustomTkinter для ручного редагування перекладів.
- `progress_viewer.py` — статистика прогресу локалізації за статусами.
- `translation_db.json` — база перекладу (Translation Memory): ключ = англійський текст, значення = `{translation, status, comment}`.

## Статуси перекладу

`empty` — не перекладено, `draft` — чорновик, `draft_google` — машинний переклад, `approved` — готово, `tag_error` — помилка тегів, `review` — потребує перевірки.

## Пайплайн

1. Витягування (`extractor.py` / `plugin_extractor.py`) → заповнення `translation_db.json` ключами зі статусом `empty`.
2. Ручне редагування (`editor_gui.py`) → статуси `draft` / `approved`.
3. Ін'єкція (`plugin_injector.py`, `injector_3.py`) → запис перекладів назад у файли гри.
4. Моніторинг (`progress_viewer.py`) → прогрес за статусами.

## Запуск

```bash
python editor_gui.py        # редактор перекладів
python progress_viewer.py   # статистика прогресу
```

## Вимоги

Python 3.x, `customtkinter`, `requests` (для машинного перекладу).
