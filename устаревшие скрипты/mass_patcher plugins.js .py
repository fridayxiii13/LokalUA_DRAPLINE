import os
import re
import json
import tkinter as tk
from tkinter import filedialog, messagebox


def replace_tags_in_text(text):
    """Шукає блок LANG[1], копіює його текст і замінює ним текст у блоці LANG[2]"""
    pattern = r"(\\*LANG\[1\])(.*?)(\\*LANGEND)(\s*)(\\*LANG\[2\])(.*?)(\\*LANGEND)"

    def replacer(match):
        lang1_tag = match.group(1)
        english_text = match.group(2)
        langend1 = match.group(3)
        spacer = match.group(4)
        lang2_tag = match.group(5)
        langend2 = match.group(7)

        # Вставляємо english_text замість оригінального китайського тексту (group(6))
        return f"{lang1_tag}{english_text}{langend1}{spacer}{lang2_tag}{english_text}{langend2}"

    return re.sub(pattern, replacer, text, flags=re.DOTALL)


def process_json_data(data):
    """Рекурсивний обхід JSON-структури"""
    if isinstance(data, dict):
        return {k: process_json_data(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [process_json_data(item) for item in data]
    elif isinstance(data, str):
        return replace_tags_in_text(data)
    else:
        return data


def main():
    # Ініціалізація прихованого головного вікна Tkinter
    root = tk.Tk()
    root.withdraw()

    # Вікно вибору файлів
    file_paths = filedialog.askopenfilenames(
        title="Оберіть файли гри для перекладу (.json, .js)",
        filetypes=[("Game Files", "*.json *.js"), ("All Files", "*.*")]
    )

    if not file_paths:
        print("Скасовано: Файли не вибрано.")
        return

    # Створюємо папку 'patched_files' у тій самій директорії, де лежить перший вибраний файл
    base_dir = os.path.dirname(file_paths[0])
    output_dir = os.path.join(base_dir, "patched_files")
    os.makedirs(output_dir, exist_ok=True)

    print(f"Початок обробки. Файли будуть збережені у:\n{output_dir}\n")

    success_count = 0

    for file_path in file_paths:
        filename = os.path.basename(file_path)
        output_path = os.path.join(output_dir, filename)

        try:
            # Для JSON-файлів (Map*.json, CommonEvents.json тощо) використовуємо безпечний парсинг
            # Для JSON-файлів (Map*.json, CommonEvents.json тощо)
            if filename.endswith(".json"):
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                patched_data = process_json_data(data)

                with open(output_path, 'w', encoding='utf-8') as f:
                    # Якщо файл містить список (як більшість баз RPG Maker)
                    if isinstance(patched_data, list):
                        f.write("[\n")
                        # Кожен об'єкт записується компактно, але з нового рядка
                        lines = [json.dumps(item, ensure_ascii=False, separators=(',', ':')) for item in patched_data]
                        f.write(",\n".join(lines))
                        f.write("\n]")
                    # Якщо це звичайний словник (наприклад System.json)
                    else:
                        json.dump(patched_data, f, ensure_ascii=False, indent=2)

            # Для JavaScript-файлів (plugins.js) використовуємо заміну як у сирому тексті
            else:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                patched_content = replace_tags_in_text(content)

                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(patched_content)

            print(f"[+] Успішно оновлено: {filename}")
            success_count += 1

        except Exception as e:
            print(f"[-] Помилка з файлом {filename}: {e}")

    # Сповіщення про завершення
    print(f"\nГотово! Оброблено файлів: {success_count}.")
    messagebox.showinfo("Успіх", f"Обробку завершено!\nОброблено файлів: {success_count}\n\nЗбережено у:\n{output_dir}")


if __name__ == "__main__":
    main()