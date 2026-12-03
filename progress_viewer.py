import json
import os


def show_progress():
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "translation_db.json")

    if not os.path.exists(db_path):
        print("[-] Файл translation_db.json не знайдено.")
        return

    with open(db_path, 'r', encoding='utf-8') as f:
        tm = json.load(f)

    total_lines = len(tm)
    if total_lines == 0:
        print("[-] База перекладу порожня.")
        return

    translated_lines = 0
    # Додано новий статус draft_google до базового словника
    status_counts = {"approved": 0, "draft": 0, "draft_google": 0, "tag_error": 0, "review": 0, "empty": 0}

    for key, data in tm.items():
        status = data.get('status', 'empty')

        # Будь-який статус, окрім empty, вважається перекладеним (включно з draft_google)
        if status != 'empty':
            translated_lines += 1

        if status in status_counts:
            status_counts[status] += 1
        else:
            status_counts[status] = 1

    # Візуальна шкала
    percent = (translated_lines / total_lines) * 100 if total_lines > 0 else 0
    bar_length = 40
    filled_length = int(bar_length * translated_lines // total_lines) if total_lines > 0 else 0
    bar = '█' * filled_length + '-' * (bar_length - filled_length)

    print("\n" + "=" * 50)
    print(f"📊 ПРОГРЕС ЛОКАЛІЗАЦІЇ")
    print("=" * 50)
    print(f"[{bar}] {percent:.1f}%")
    print(f"Всього рядків: {total_lines}")
    print(f"Перекладено:   {translated_lines}")
    print(f"Залишилось:    {total_lines - translated_lines}")
    print("-" * 50)
    print("Детальна статистика:")
    print(f"✅ Approved (Готово):       {status_counts.get('approved', 0)}")
    print(f"📝 Draft (Чорновик):        {status_counts.get('draft', 0)}")
    print(f"🌐 Draft Google (Машинний): {status_counts.get('draft_google', 0)}")
    print(f"⚠️ Tag Error (Теги):        {status_counts.get('tag_error', 0)}")
    print(f"🔍 Review (Ієрогліфи):      {status_counts.get('review', 0)}")
    print(f"⏳ Empty (Не перекладено):  {status_counts.get('empty', 0)}")

    # Виведення невідомих статусів, якщо такі з'являться в майбутньому
    unknown_statuses = {k: v for k, v in status_counts.items() if
                        k not in ["approved", "draft", "draft_google", "tag_error", "review", "empty"]}
    if unknown_statuses:
        print("-" * 50)
        print("Інші статуси:")
        for k, v in unknown_statuses.items():
            print(f"❓ {k.capitalize()}: {v}")

    print("=" * 50 + "\n")


if __name__ == "__main__":
    show_progress()