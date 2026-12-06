import json
import time
import os
import requests


def google_quality_translator(limit=200, delay=1.5):
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../translation_db.json")

    if not os.path.exists(db_path):
        print("[-] Файл translation_db.json не знайдено.")
        return

    with open(db_path, 'r', encoding='utf-8') as f:
        tm = json.load(f)

    critical_chars = r"\{}[]"

    # Збираємо ключі, які потребують перекладу
    keys_to_translate = [k for k, v in tm.items() if v.get('status') == 'draft']
    keys_to_translate = keys_to_translate[:limit]

    if not keys_to_translate:
        print("[-] Немає рядків зі статусом 'draft' для перекладу.")
        return

    print(f"[i] Знайдено {len(keys_to_translate)} рядків. Запуск поштучного перекладу в максимальній якості...")
    processed_count = 0

    # Маскуємось під реальний браузер
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    url = "https://translate.googleapis.com/translate_a/single"

    for original_key in keys_to_translate:
        data_entry = tm[original_key]
        processed_count += 1

        print(f"[{processed_count}/{len(keys_to_translate)}] Переклад: {original_key[:45]}...")

        try:
            params = {
                "client": "gtx",
                "sl": "en",
                "tl": "uk",
                "dt": "t",
                "q": original_key
            }

            # Відправляємо чистий текст без жодних роздільників
            response = requests.get(url, params=params, headers=headers, timeout=15)
            response.raise_for_status()

            # Парсимо відповідь
            response_data = response.json()
            trans_text = "".join([segment[0] for segment in response_data[0] if segment[0]])

            # Строга математична валідація тегів
            orig_counts = {char: original_key.count(char) for char in critical_chars}
            trans_counts = {char: trans_text.count(char) for char in critical_chars}

            if orig_counts == trans_counts and not trans_text.endswith('\\'):
                data_entry['translation'] = trans_text
                data_entry['status'] = 'draft_google'
            else:
                data_entry['translation'] = trans_text
                data_entry['status'] = 'tag_error'

            # Збереження кожні 10 рядків
            if processed_count % 10 == 0:
                with open(db_path, 'w', encoding='utf-8') as f:
                    json.dump(tm, f, ensure_ascii=False, indent=2)

            # Пауза для захисту від бану
            time.sleep(delay)

        except Exception as e:
            print(f"\n[-] Помилка з'єднання: {e}")
            print("[!] Можливо, тимчасове обмеження Google. Зробіть перерву.")
            break

    # Фінальне збереження
    with open(db_path, 'w', encoding='utf-8') as f:
        json.dump(tm, f, ensure_ascii=False, indent=2)

    print(f"\n✅ Сесію завершено! Оброблено рядків: {processed_count}")


if __name__ == "__main__":
    # Відправляємо по 1 рядку з паузою 1.5 сек (безпечно для Google Chrome API)
    google_quality_translator(limit=200, delay=1)