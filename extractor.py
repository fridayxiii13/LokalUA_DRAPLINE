import json
import re
import os
import tkinter as tk
from tkinter import filedialog


class TranslationExtractor:
    def __init__(self, db_path):
        self.db_path = db_path
        self.tm = {}  # Translation Memory
        self.lang_regex = re.compile(r"\\LANG\[1\](.*?)\\LANGEND", flags=re.DOTALL)
        self.load_existing_tm()

    def load_existing_tm(self):
        """Загружает базу, если она уже существует, чтобы не затереть готовый перевод при апдейтах"""
        if os.path.exists(self.db_path):
            with open(self.db_path, 'r', encoding='utf-8') as f:
                self.tm = json.load(f)
            print(f"[i] Загружена существующая база: {len(self.tm)} строк.")

    def save_tm(self):
        with open(self.db_path, 'w', encoding='utf-8') as f:
            json.dump(self.tm, f, ensure_ascii=False, indent=2)
        print(f"\n[+] База перевода обновлена! Всего уникальных ключей: {len(self.tm)}")
        print(f"[i] Файл сохранен по пути: {self.db_path}")

    def add_to_tm(self, text):
        if not text or not isinstance(text, str):
            return
        text = text.strip()
        if not text:
            return

        if text not in self.tm:
            self.tm[text] = {
                "translation": "",
                "status": "empty"
            }

    def extract_from_string(self, text):
        """Ищет теги \LANG[1] в любом строковом значении"""
        matches = self.lang_regex.findall(text)
        for match in matches:
            self.add_to_tm(match)

    def parse_event_list(self, event_list):
        """Анализирует логику ивентов RPG Maker"""
        in_english_branch = False
        branch_indent = -1
        current_dialogue = []

        def save_dialogue():
            if current_dialogue:
                self.add_to_tm("\n".join(current_dialogue))
                current_dialogue.clear()

        for command in event_list:
            code = command.get('code')
            indent = command.get('indent', 0)
            params = command.get('parameters', [])

            # Выход из логической ветки
            if in_english_branch and indent <= branch_indent:
                if code in (411, 412) or indent < branch_indent:
                    save_dialogue()
                    in_english_branch = False

            # Вход в ветку проверки языка (Variable 65 == 1)
            if code == 111 and len(params) >= 5:
                if params[0] == 1 and params[1] == 65 and params[2] == 0 and params[3] == 1 and params[4] == 0:
                    in_english_branch = True
                    branch_indent = indent
                    continue

            if in_english_branch:
                if code == 401 or code == 405:  # Текст диалога или бегущий текст
                    if params:
                        current_dialogue.append(str(params[0]))
                else:
                    save_dialogue()  # Если диалог прервался другой командой, сохраняем накопленный абзац

                    if code == 102:  # Варианты выбора
                        if params and isinstance(params[0], list):
                            for choice in params[0]:
                                if "\\LANG[" not in choice:
                                    self.add_to_tm(choice)

                    elif code == 122:  # Присвоение переменной
                        if len(params) >= 5 and params[3] == 4:  # Тип - Скрипт
                            val = params[4]
                            if isinstance(val, str):
                                # Очистка от кавычек вида "'Текст'" или '"Текст"'
                                if (val.startswith("'") and val.endswith("'")) or (
                                        val.startswith('"') and val.endswith('"')):
                                    clean_val = val[1:-1]
                                    if "\\LANG[" not in clean_val:
                                        self.add_to_tm(clean_val)

    def walk_json(self, data):
        """Рекурсивный обход всего JSON"""
        if isinstance(data, dict):
            # Проверка, содержит ли словарь список команд ивента
            if 'list' in data and isinstance(data['list'], list) and len(data['list']) > 0:
                if isinstance(data['list'][0], dict) and 'code' in data['list'][0]:
                    self.parse_event_list(data['list'])

            for k, v in data.items():
                if isinstance(v, str):
                    self.extract_from_string(v)
                else:
                    self.walk_json(v)

        elif isinstance(data, list):
            for item in data:
                if isinstance(item, str):
                    self.extract_from_string(item)
                else:
                    self.walk_json(item)

    def process_directory(self, directory):
        print(f"Сканирование папки: {directory}\n")
        for filename in os.listdir(directory):
            if filename.endswith(".json") and filename != "translation_db.json":
                filepath = os.path.join(directory, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    self.walk_json(data)
                    print(f"Просканирован: {filename}")
                except Exception as e:
                    print(f"[-] Ошибка чтения {filename}: {e}")
        self.save_tm()


if __name__ == "__main__":
    # База перевода всегда сохраняется там же, где лежит этот Python-скрипт (в проекте локализатора)
    current_dir = os.path.dirname(os.path.abspath(__file__))
    db_file = os.path.join(current_dir, "translation_db.json")

    # Вызов окна выбора папки с игрой
    root = tk.Tk()
    root.withdraw()
    game_directory = filedialog.askdirectory(title="Выберите папку data с файлами игры (.json)")

    if game_directory:
        extractor = TranslationExtractor(db_file)
        extractor.process_directory(game_directory)
    else:
        print("Отменено: Папка не выбрана.")