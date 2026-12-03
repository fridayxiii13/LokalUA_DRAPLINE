import json
import re
import os
import copy
import tkinter as tk
from tkinter import filedialog


class TranslationInjector:
    def __init__(self, db_path):
        with open(db_path, 'r', encoding='utf-8') as f:
            self.tm = json.load(f)

        # Загружаем только переведенные строки
        self.translations = {}
        for key, data in self.tm.items():
            if data.get('translation') and data.get('status') in ['draft', 'approved']:
                self.translations[key] = data['translation']

        print(f"[i] Загружено переводов для инъекции: {len(self.translations)}")

    def patch_string(self, text):
        # 1. Замена внутри мультиязычных тегов \LANG
        if r"\LANG[1]" in text and r"\LANG[2]" in text:
            pattern = r"(\\*LANG\[1\])(.*?)(\\*LANGEND)(\s*)(\\*LANG\[2\])(.*?)(\\*LANGEND)"

            def replacer(match):
                lang1_tag = match.group(1)
                english_text = match.group(2)
                langend1 = match.group(3)
                spacer = match.group(4)
                lang2_tag = match.group(5)
                langend2 = match.group(7)

                translated_text = self.translations.get(english_text, english_text)
                return f"{lang1_tag}{english_text}{langend1}{spacer}{lang2_tag}{translated_text}{langend2}"

            return re.sub(pattern, replacer, text, flags=re.DOTALL)

        # 2. Обычная замена строк
        if text in self.translations:
            return self.translations[text]

        return text

    def translate_event_block(self, eng_block, eng_base_indent, chn_base_indent):
        """Переводит скопированный английский блок логики для вставки в китайскую ветку"""
        translated_block = []
        delta_indent = chn_base_indent - eng_base_indent

        i = 0
        while i < len(eng_block):
            cmd = copy.deepcopy(eng_block[i])
            cmd['indent'] += delta_indent  # Корректируем отступы для RPG Maker
            code = cmd.get('code')

            # Перевод диалогов (идут подряд блоками 401)
            if code in (401, 405):
                dialogue_lines = []
                while i < len(eng_block) and eng_block[i].get('code') == code:
                    dialogue_lines.append(str(eng_block[i].get('parameters', [''])[0]))
                    i += 1

                full_text = "\n".join(dialogue_lines)
                translated_text = self.translations.get(full_text, full_text)

                # Разбиваем переведенный текст обратно на строки 401
                for line in translated_text.split('\n'):
                    new_cmd = {
                        "code": code,
                        "indent": cmd['indent'],
                        "parameters": [line]
                    }
                    translated_block.append(new_cmd)
                continue

            # Перевод выборов (Да/Нет и т.д.)
            elif code == 102:
                params = cmd.get('parameters', [])
                if params and isinstance(params[0], list):
                    new_choices = []
                    for choice in params[0]:
                        new_choices.append(self.translations.get(choice, choice))
                    cmd['parameters'][0] = new_choices

            # Перевод строковых переменных (префиксы предметов)
            elif code == 122:
                params = cmd.get('parameters', [])
                if len(params) >= 5 and params[3] == 4:
                    val = params[4]
                    if isinstance(val, str):
                        if val.startswith("'") and val.endswith("'"):
                            clean_val = val[1:-1]
                            trans_val = self.translations.get(clean_val, clean_val)
                            cmd['parameters'][4] = f"'{trans_val}'"
                        elif val.startswith('"') and val.endswith('"'):
                            clean_val = val[1:-1]
                            trans_val = self.translations.get(clean_val, clean_val)
                            cmd['parameters'][4] = f'"{trans_val}"'

            translated_block.append(cmd)
            i += 1

        return translated_block

    def process_event_list(self, event_list):
        """Парсит список команд RPG Maker, заменяя китайскую логику на переведенную английскую"""
        new_list = []
        i = 0
        last_eng_block = []
        eng_base_indent = 0

        while i < len(event_list):
            cmd = event_list[i]
            code = cmd.get('code')
            indent = cmd.get('indent', 0)
            params = cmd.get('parameters', [])

            # Нашли английскую ветку (Language == 1)
            if code == 111 and len(params) >= 5 and params[0:5] == [1, 65, 0, 1, 0]:
                eng_base_indent = indent
                start_idx = i + 1
                end_idx = start_idx
                # Ищем конец ветки
                while end_idx < len(event_list):
                    next_cmd = event_list[end_idx]
                    if next_cmd.get('indent', 0) == eng_base_indent and next_cmd.get('code') in (411, 412):
                        break
                    end_idx += 1
                last_eng_block = [dict(c) for c in event_list[start_idx:end_idx]]

            # Нашли китайскую ветку (Language == 2)
            elif code == 111 and len(params) >= 5 and params[0:5] == [1, 65, 0, 2, 0]:
                chn_base_indent = indent
                start_idx = i + 1
                end_idx = start_idx
                while end_idx < len(event_list):
                    next_cmd = event_list[end_idx]
                    if next_cmd.get('indent', 0) == chn_base_indent and next_cmd.get('code') in (411, 412):
                        break
                    end_idx += 1

                # Заменяем содержимое китайской ветки на переведенную английскую
                if last_eng_block:
                    translated_block = self.translate_event_block(last_eng_block, eng_base_indent, chn_base_indent)
                    new_list.append(cmd)  # Оставляем проверку на Lang == 2
                    new_list.extend(translated_block)  # Вставляем переведенный текст
                    i = end_idx  # Пропускаем старый китайский текст
                    continue

            new_list.append(cmd)
            i += 1

        return new_list

    def walk_json(self, data):
        """Рекурсивный обход структуры с перехватом массивов логики ивентов"""
        if isinstance(data, dict):
            # Перехват списка команд события
            if 'list' in data and isinstance(data['list'], list) and len(data['list']) > 0:
                if isinstance(data['list'][0], dict) and 'code' in data['list'][0]:
                    data['list'] = self.process_event_list(data['list'])

            return {k: self.walk_json(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self.walk_json(item) for item in data]
        elif isinstance(data, str):
            return self.patch_string(data)
        else:
            return data

    def process_directory(self, input_dir):
        output_dir = os.path.join(input_dir, "patched_json")
        os.makedirs(output_dir, exist_ok=True)

        print(f"\nПочаток сборки патча в папку: {output_dir}")
        for filename in os.listdir(input_dir):
            if filename.endswith(".json") and filename != "translation_db.json":
                filepath = os.path.join(input_dir, filename)
                out_filepath = os.path.join(output_dir, filename)

                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        data = json.load(f)

                    patched_data = self.walk_json(data)

                    with open(out_filepath, 'w', encoding='utf-8') as f:
                        if isinstance(patched_data, list):
                            f.write("[\n")
                            lines = [json.dumps(item, ensure_ascii=False, separators=(',', ':')) for item in
                                     patched_data]
                            f.write(",\n".join(lines))
                            f.write("\n]")
                        else:
                            json.dump(patched_data, f, ensure_ascii=False, indent=2)
                    print(f"[+] Пропатчено: {filename}")
                except Exception as e:
                    print(f"[-] Ошибка обработки {filename}: {e}")


if __name__ == "__main__":
    current_dir = os.path.dirname(os.path.abspath(__file__))
    db_file = os.path.join(current_dir, "../translation_db.json")

    if not os.path.exists(db_file):
        print("Ошибка: translation_db.json не найден!")
        exit()

    root = tk.Tk()
    root.withdraw()
    game_directory = filedialog.askdirectory(title="Выберите папку data с файлами игры")

    if game_directory:
        injector = TranslationInjector(db_file)
        injector.process_directory(game_directory)
    else:
        print("Отменено.")