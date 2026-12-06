import json
import re
import os


def find_cjk_errors():
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../translation_db.json")

    with open(db_path, 'r', encoding='utf-8') as f:
        tm = json.load(f)

    # Регулярний вираз для пошуку Хірагани, Катакани та уніфікованих ієрогліфів CJK
    cjk_pattern = re.compile(r'[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FFF\u3400-\u4DBF\uAC00-\uD7AF]')

    flagged_count = 0

    for key, data in tm.items():
        trans_text = data.get('translation', '')
        status = data.get('status', '')

        # Перевіряємо лише рядки, де є якийсь текст
        if trans_text and status != 'empty':
            if cjk_pattern.search(trans_text):
                # Змінюємо статус на спеціальний маркер
                data['status'] = 'review'
                flagged_count += 1

    # Зберігаємо оновлену базу
    with open(db_path, 'w', encoding='utf-8') as f:
        json.dump(tm, f, ensure_ascii=False, indent=2)

    print(f"✅ Перевірка завершена!")
    print(f"⚠️ Знайдено рядків із азійськими символами: {flagged_count} (статус змінено на 'review')")


if __name__ == "__main__":
    find_cjk_errors()