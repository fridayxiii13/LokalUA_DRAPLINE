import json
import os


def mark_ca_errors():
    db_path = "../translation_db.json"

    if not os.path.exists(db_path):
        print("Файл базы translation_db.json не найден.")
        return

    with open(db_path, 'r', encoding='utf-8') as f:
        tm = json.load(f)

    error_count = 0
    marker = "переірка \\ca"

    for orig, data in tm.items():
        trans = data.get("translation", "")
        # Пропускаем пустые переводы
        if not trans:
            continue

        has_error = False

        # 1. Оригинал начинается с \ca, а перевод — нет (с учетом возможных пробелов)
        if orig.lstrip().startswith(r"\ca") and not trans.lstrip().startswith(r"\ca"):
            has_error = True

        # 2. Тег \ca стоит не с новой строки или встречается несколько раз в одной строке
        for line in trans.split('\n'):
            ca_count = line.count(r"\ca")
            if ca_count > 1:
                has_error = True
                break
            elif ca_count == 1:
                # Если перед \ca есть любой текст, кроме невидимых пробелов
                if line.split(r"\ca")[0].strip() != "":
                    has_error = True
                    break

        if has_error:
            comment = data.get("comment", "")
            if marker not in comment:
                data["comment"] = f"{marker} | {comment}" if comment else marker
            error_count += 1

    with open(db_path, 'w', encoding='utf-8') as f:
        json.dump(tm, f, ensure_ascii=False, indent=2)

    print(f"[+] Проверка завершена. Найдено и отмечено маркером '{marker}': {error_count} шт.")


if __name__ == "__main__":
    mark_ca_errors()