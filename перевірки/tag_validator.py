import json
import re
import os


def fix_and_validate_tags():
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../translation_db.json")

    with open(db_path, 'r', encoding='utf-8') as f:
        tm = json.load(f)

    # Регулярки для тегов
    tag_pattern = re.compile(r'\\[a-zA-Z]+(?:\[\d+\])?')
    prefix_pattern = re.compile(r'^(\s*(?:\\[a-zA-Z]+(?:\[\d+\])?\s*)+)')

    # Символы для строгого математического подсчета
    critical_chars = r"\{}[]"

    fixed_count = 0
    error_count = 0

    for key, data in tm.items():
        status = data.get('status', 'empty')
        if status == 'empty':
            continue

        trans_text = data.get('translation', '')
        if not trans_text:
            continue

        orig_tags = tag_pattern.findall(key)
        trans_tags = tag_pattern.findall(trans_text)

        # 1. АВТОФИКС: Восстановление стартовых тегов
        if orig_tags != trans_tags:
            prefix_match = prefix_pattern.match(key)
            if prefix_match:
                orig_prefix = prefix_match.group(1)
                prefix_tags = tag_pattern.findall(orig_prefix)
                missing_all = all(tag not in trans_tags for tag in prefix_tags)

                if missing_all:
                    data['translation'] = orig_prefix + trans_text.lstrip()
                    trans_text = data['translation']  # Обновляем для дальнейших проверок

                    new_trans_tags = tag_pattern.findall(trans_text)
                    if orig_tags == new_trans_tags:
                        fixed_count += 1

        # 2. СТРОГАЯ ВАЛИДАЦИЯ: Подсчет контрольных символов
        orig_counts = {char: key.count(char) for char in critical_chars}
        trans_counts = {char: trans_text.count(char) for char in critical_chars}

        has_error = False

        # Если количество слешей или скобок не совпадает
        if orig_counts != trans_counts:
            has_error = True

        # Проверка на фатальный оборванный слеш в конце строки (ломает JSON)
        if trans_text.endswith('\\'):
            has_error = True

        # Применяем статусы
        if has_error:
            data['status'] = 'tag_error'
            error_count += 1
        elif status == 'tag_error':
            # Если автофикс починил строку или мы ее исправили руками, снимаем статус ошибки
            data['status'] = 'draft'

    # Сохраняем обновленную базу
    with open(db_path, 'w', encoding='utf-8') as f:
        json.dump(tm, f, ensure_ascii=False, indent=2)

    print(f"✅ Успешно восстановлено потерянных стартовых тегов: {fixed_count}")
    print(f"⚠️ Найдено критических ошибок форматирования (статус 'tag_error'): {error_count}")


if __name__ == "__main__":
    fix_and_validate_tags()