import json
import re
import os
import tkinter as tk
from tkinter import filedialog, messagebox


class PluginExtractor:
    def __init__(self, db_path):
        self.db_path = db_path
        self.tm = {}
        self.load_existing_tm()

        # Шукаємо блоки LANG[1], ігноруючи кількість екрануючих слешів перед тегами
        self.pattern = re.compile(r"\\*LANG\[1\](.*?)\\*LANGEND", flags=re.DOTALL)

    def load_existing_tm(self):
        if os.path.exists(self.db_path):
            with open(self.db_path, 'r', encoding='utf-8') as f:
                self.tm = json.load(f)
            print(f"[i] Завантажено існуючу базу: {len(self.tm)} рядків.")

    def save_tm(self):
        with open(self.db_path, 'w', encoding='utf-8') as f:
            json.dump(self.tm, f, ensure_ascii=False, indent=2)
        print(f"\n[+] Базу перекладу оновлено! Всього унікальних ключів: {len(self.tm)}")

    def add_to_tm(self, text):
        if not text: return
        text = text.strip()
        if not text: return

        if text not in self.tm:
            self.tm[text] = {
                "translation": "",
                "status": "empty"
            }

    def process_files(self, file_paths):
        initial_count = len(self.tm)

        for file_path in file_paths:
            filename = os.path.basename(file_path)
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                matches = self.pattern.findall(content)
                for match in matches:
                    # Математичне стиснення слешів: перетворюємо \\\\\\\\ на \
                    clean_text = re.sub(r'\\{2,}', r'\\', match)
                    self.add_to_tm(clean_text)

                print(f"[+] Проскановано: {filename} (знайдено {len(matches)} блоків LANG[1])")
            except Exception as e:
                print(f"[-] Помилка читання файлу {filename}: {e}")

        self.save_tm()

        added = len(self.tm) - initial_count
        messagebox.showinfo(
            "Успіх",
            f"Екстракцію з плагінів завершено!\n\nНових рядків додано: {added}\nВсього в базі: {len(self.tm)}"
        )


def main():
    root = tk.Tk()
    root.withdraw()

    current_dir = os.path.dirname(os.path.abspath(__file__))
    db_file = os.path.join(current_dir, "translation_db.json")

    # Виклик вікна вибору лише для JS файлів
    file_paths = filedialog.askopenfilenames(
        title="Оберіть файли плагінів (.js)",
        filetypes=[("JavaScript Files", "*.js")]
    )

    if file_paths:
        extractor = PluginExtractor(db_file)
        extractor.process_files(file_paths)
    else:
        print("Скасовано: Файли не вибрано.")


if __name__ == "__main__":
    main()