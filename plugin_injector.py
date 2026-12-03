import json
import re
import os
import tkinter as tk
from tkinter import filedialog, messagebox


class PluginInjector:
    def __init__(self, db_path):
        # Загружаем базу переводов
        with open(db_path, 'r', encoding='utf-8') as f:
            self.tm = json.load(f)

        # Берем только нужные статусы (включая машинный перевод)
        self.translations = {}
        for key, data in self.tm.items():
            if data.get('translation') and data.get('status') in ['draft', 'approved', 'draft_google']:
                self.translations[key] = data['translation']

        print(f"[i] Загружено {len(self.translations)} перекладів для ін'єкції в плагіни.")

    def patch_js_content(self, text):
        # Регулярное выражение делает блок LANG[2] необязательным, чтобы чинить пропущенные ветки
        pattern = r"(\\*LANG\[1\])(.*?)(\\*LANGEND)(?:(\s*)(\\*LANG\[2\])(.*?)(\\*LANGEND))?"

        def replacer(match):
            lang1_tag = match.group(1)
            english_text = match.group(2)
            langend1 = match.group(3)
            spacer = match.group(4) or ""
            lang2_tag = match.group(5)
            langend2 = match.group(7)

            # Определяем, сколько слешей использует плагин (например, "\\\\\\\\")
            bs_prefix = lang1_tag.replace("LANG[1]", "")

            # Сжимаем множественные слеши до одного (\\\\\\\\c[1] -> \c[1]) для поиска в базе
            lookup_text = re.sub(r'\\{2,}', r'\\', english_text)
            lookup_text_stripped = lookup_text.strip()

            # Ищем в базе
            if lookup_text_stripped in self.translations:
                # Возвращаем пробелы по краям, если они были в оригинале
                leading_spaces = lookup_text[:len(lookup_text) - len(lookup_text.lstrip())]
                trailing_spaces = lookup_text[len(lookup_text.rstrip()):]
                translated_raw = leading_spaces + self.translations[lookup_text_stripped] + trailing_spaces

                # Экранируем украинский перевод обратно нужным количеством слешей
                translated_escaped = translated_raw.replace('\\', bs_prefix)
            else:
                # Если перевода нет, дублируем английский текст
                translated_escaped = english_text

            # Если разработчик забыл добавить тег \LANG[2], создаем его искусственно
            if not lang2_tag:
                lang2_tag = bs_prefix + "LANG[2]"
                langend2 = bs_prefix + "LANGEND"

            return f"{lang1_tag}{english_text}{langend1}{spacer}{lang2_tag}{translated_escaped}{langend2}"

        return re.sub(pattern, replacer, text, flags=re.DOTALL)

    def process_files(self, file_paths):
        if not file_paths:
            return

        base_dir = os.path.dirname(file_paths[0])
        output_dir = os.path.join(base_dir, "patched_js")
        os.makedirs(output_dir, exist_ok=True)

        success_count = 0

        print(f"\nПочаток обробки. Файли будуть збережені у:\n{output_dir}\n")

        for file_path in file_paths:
            filename = os.path.basename(file_path)
            output_path = os.path.join(output_dir, filename)

            try:
                # Читаем как сырой текст
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()

                # Патчим
                patched_content = self.patch_js_content(content)

                # Сохраняем
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(patched_content)

                print(f"[+] Пропатчено: {filename}")
                success_count += 1

            except Exception as e:
                print(f"[-] Помилка з файлом {filename}: {e}")

        messagebox.showinfo("Успіх",
                            f"Обробку JS завершено!\nОброблено файлів: {success_count}\n\nЗбережено у:\n{output_dir}")


def main():
    root = tk.Tk()
    root.withdraw()

    current_dir = os.path.dirname(os.path.abspath(__file__))
    db_file = os.path.join(current_dir, "translation_db.json")

    if not os.path.exists(db_file):
        messagebox.showerror("Помилка", "translation_db.json не знайдено в папці зі скриптом!")
        return

    # Выбираем только JS файлы
    file_paths = filedialog.askopenfilenames(
        title="Оберіть файли плагінів для перекладу (plugins.js)",
        filetypes=[("JavaScript Files", "*.js")]
    )

    if file_paths:
        injector = PluginInjector(db_file)
        injector.process_files(file_paths)
    else:
        print("Скасовано.")


if __name__ == "__main__":
    main()