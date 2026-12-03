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
            if data.get('translation') and data.get('status') in ['draft', 'approved', 'draft_google']:
                self.translations[key] = data['translation']

        # Множество для хранения ненайденных фраз
        self.untranslated_log = set()

        # Регулярное выражение для поиска японских символов
        self.japanese_pattern = re.compile(r'[\u3040-\u309F\u30A0-\u30FF\u4E00-\u9FFF]')

        print(f"[i] Загружено переводов для инъекции: {len(self.translations)}")

    def log_missed(self, text):
        """Добавляет текст в лог, только если он не пустой и НЕ содержит японских иероглифов"""
        if text and text.strip():
            # Если в тексте НЕТ японских символов, и его нет в базе
            if not self.japanese_pattern.search(text) and text.strip() not in self.translations:
                self.untranslated_log.add(text)

    def patch_string(self, text, skip_exact=False):
        # 1. Замена внутри мультиязычных тегов \LANG (работает всегда)
        if r"\LANG[1]" in text and r"\LANG[2]" in text:
            pattern = r"(\\*LANG\[1\])(.*?)(\\*LANGEND)(\s*)(\\*LANG\[2\])(.*?)(\\*LANGEND)"

            def replacer(match):
                lang1_tag = match.group(1)
                english_text = match.group(2)
                langend1 = match.group(3)
                spacer = match.group(4)
                lang2_tag = match.group(5)
                langend2 = match.group(7)

                # Убираем невидимые пробелы по краям для точного поиска в базе
                lookup_text = english_text.strip()

                if lookup_text in self.translations:
                    # Если перевод найден, возвращаем ему оригинальные невидимые отступы
                    leading_spaces = english_text[:len(english_text) - len(english_text.lstrip())]
                    trailing_spaces = english_text[len(english_text.rstrip()):]
                    translated_text = leading_spaces + self.translations[lookup_text] + trailing_spaces
                else:
                    self.log_missed(english_text)
                    translated_text = english_text

                return f"{lang1_tag}{english_text}{langend1}{spacer}{lang2_tag}{translated_text}{langend2}"

            return re.sub(pattern, replacer, text, flags=re.DOTALL)

        # 2. Обычная замена строк (отключается внутри блоков событий)
        if not skip_exact:
            lookup_text = text.strip()
            if lookup_text in self.translations:
                leading = text[:len(text) - len(text.lstrip())]
                trailing = text[len(text.rstrip()):]
                return leading + self.translations[lookup_text] + trailing

        return text

    def translate_event_block(self, eng_block, eng_base_indent, chn_base_indent):
        """Переводит скопированный английский блок логики для вставки в китайскую ветку"""
        translated_block = []
        delta_indent = chn_base_indent - eng_base_indent

        i = 0
        while i < len(eng_block):
            cmd = copy.deepcopy(eng_block[i])
            cmd['indent'] += delta_indent
            code = cmd.get('code')

            if code in (401, 405):
                dialogue_lines = []
                while i < len(eng_block) and eng_block[i].get('code') == code:
                    dialogue_lines.append(str(eng_block[i].get('parameters', [''])[0]))
                    i += 1

                full_text = "\n".join(dialogue_lines)
                lookup_text = full_text.strip()

                if lookup_text in self.translations:
                    leading = full_text[:len(full_text) - len(full_text.lstrip())]
                    trailing = full_text[len(full_text.rstrip()):]
                    translated_text = leading + self.translations[lookup_text] + trailing
                else:
                    self.log_missed(full_text)
                    translated_text = full_text

                for line in translated_text.split('\n'):
                    new_cmd = {
                        "code": code,
                        "indent": cmd['indent'],
                        "parameters": [line]
                    }
                    translated_block.append(new_cmd)
                continue

            elif code == 102:
                params = cmd.get('parameters', [])
                if params and isinstance(params[0], list):
                    new_choices = []
                    for choice in params[0]:
                        lookup_choice = choice.strip()
                        if lookup_choice in self.translations:
                            leading = choice[:len(choice) - len(choice.lstrip())]
                            trailing = choice[len(choice.rstrip()):]
                            new_choices.append(leading + self.translations[lookup_choice] + trailing)
                        else:
                            self.log_missed(choice)
                            new_choices.append(choice)
                    cmd['parameters'][0] = new_choices

            elif code == 122:
                params = cmd.get('parameters', [])
                if len(params) >= 5 and params[3] == 4:
                    val = params[4]
                    if isinstance(val, str):
                        if val.startswith("'") and val.endswith("'"):
                            clean_val = val[1:-1]
                            lookup_val = clean_val.strip()
                            if lookup_val in self.translations:
                                leading = clean_val[:len(clean_val) - len(clean_val.lstrip())]
                                trailing = clean_val[len(clean_val.rstrip()):]
                                cmd['parameters'][4] = f"'{leading}{self.translations[lookup_val]}{trailing}'"
                            else:
                                self.log_missed(clean_val)
                        elif val.startswith('"') and val.endswith('"'):
                            clean_val = val[1:-1]
                            lookup_val = clean_val.strip()
                            if lookup_val in self.translations:
                                leading = clean_val[:len(clean_val) - len(clean_val.lstrip())]
                                trailing = clean_val[len(clean_val.rstrip()):]
                                cmd['parameters'][4] = f'"{leading}{self.translations[lookup_val]}{trailing}"'
                            else:
                                self.log_missed(clean_val)

            translated_block.append(cmd)
            i += 1

        return translated_block

    def process_event_list(self, event_list):
        """Парсит список команд RPG Maker, защищая оригинал и заменяя только нужное"""
        new_list = []
        i = 0
        last_eng_block = []

        while i < len(event_list):
            cmd = event_list[i]
            code = cmd.get('code')
            indent = cmd.get('indent', 0)
            params = cmd.get('parameters', [])

            # 1. НАШЛИ АНГЛИЙСКУЮ ВЕТКУ: Защищаем ее от перевода
            if code == 111 and len(params) >= 5 and params[0:5] == [1, 65, 0, 1, 0]:
                eng_base_indent = indent
                start_idx = i + 1
                end_idx = start_idx
                while end_idx < len(event_list):
                    next_cmd = event_list[end_idx]
                    if next_cmd.get('indent', 0) == eng_base_indent and next_cmd.get('code') in (411, 412):
                        break
                    end_idx += 1

                last_eng_block = [dict(c) for c in event_list[start_idx:end_idx]]

                # Сохраняем английскую ветку КАК ЕСТЬ, не изменяя
                new_list.append(cmd)
                new_list.extend(event_list[start_idx:end_idx])
                i = end_idx
                continue

            # 2. НАШЛИ КИТАЙСКУЮ ВЕТКУ: Вставляем сюда перевод
            elif code == 111 and len(params) >= 5 and params[0:5] == [1, 65, 0, 2, 0]:
                chn_base_indent = indent
                start_idx = i + 1
                end_idx = start_idx
                while end_idx < len(event_list):
                    next_cmd = event_list[end_idx]
                    if next_cmd.get('indent', 0) == chn_base_indent and next_cmd.get('code') in (411, 412):
                        break
                    end_idx += 1

                if last_eng_block:
                    translated_block = self.translate_event_block(last_eng_block, eng_base_indent, chn_base_indent)
                    new_list.append(cmd)
                    new_list.extend(translated_block)
                    i = end_idx
                    continue

            # 3. ОДИНОЧНЫЕ ДИАЛОГИ ВНЕ ВЕТОК: Переводим на лету
            elif code in (401, 405):
                dialogue_lines = []
                temp_i = i
                while temp_i < len(event_list) and event_list[temp_i].get('code') == code and event_list[temp_i].get(
                        'indent') == indent:
                    dialogue_lines.append(str(event_list[temp_i].get('parameters', [''])[0]))
                    temp_i += 1

                full_text = "\n".join(dialogue_lines)
                lookup_text = full_text.strip()

                if lookup_text in self.translations:
                    leading = full_text[:len(full_text) - len(full_text.lstrip())]
                    trailing = full_text[len(full_text.rstrip()):]
                    translated_text = leading + self.translations[lookup_text] + trailing

                    for line in translated_text.split('\n'):
                        new_cmd = {"code": code, "indent": indent, "parameters": [line]}
                        new_list.append(new_cmd)
                else:
                    self.log_missed(full_text)
                    new_list.extend(event_list[i:temp_i])

                i = temp_i
                continue

            # 4. ОДИНОЧНЫЕ ВЫБОРЫ (102) И ПЕРЕМЕННЫЕ (122) ВНЕ ВЕТОК
            elif code == 102:
                new_cmd = copy.deepcopy(cmd)
                params = new_cmd.get('parameters', [])
                if params and isinstance(params[0], list):
                    new_choices = []
                    for choice in params[0]:
                        lookup_choice = choice.strip()
                        if lookup_choice in self.translations:
                            leading = choice[:len(choice) - len(choice.lstrip())]
                            trailing = choice[len(choice.rstrip()):]
                            new_choices.append(leading + self.translations[lookup_choice] + trailing)
                        else:
                            self.log_missed(choice)
                            new_choices.append(choice)
                    new_cmd['parameters'][0] = new_choices
                new_list.append(new_cmd)
                i += 1
                continue

            elif code == 122:
                new_cmd = copy.deepcopy(cmd)
                params = new_cmd.get('parameters', [])
                if len(params) >= 5 and params[3] == 4:
                    val = params[4]
                    if isinstance(val, str):
                        if val.startswith("'") and val.endswith("'"):
                            clean_val = val[1:-1]
                            lookup_val = clean_val.strip()
                            if lookup_val in self.translations:
                                leading = clean_val[:len(clean_val) - len(clean_val.lstrip())]
                                trailing = clean_val[len(clean_val.rstrip()):]
                                new_cmd['parameters'][4] = f"'{leading}{self.translations[lookup_val]}{trailing}'"
                            else:
                                self.log_missed(clean_val)
                        elif val.startswith('"') and val.endswith('"'):
                            clean_val = val[1:-1]
                            lookup_val = clean_val.strip()
                            if lookup_val in self.translations:
                                leading = clean_val[:len(clean_val) - len(clean_val.lstrip())]
                                trailing = clean_val[len(clean_val.rstrip()):]
                                new_cmd['parameters'][4] = f'"{leading}{self.translations[lookup_val]}{trailing}"'
                            else:
                                self.log_missed(clean_val)
                new_list.append(new_cmd)
                i += 1
                continue

            new_list.append(cmd)
            i += 1

        return new_list

    def walk_json(self, data, skip_exact=False):
        """Рекурсивный обход структуры с перехватом массивов логики ивентов"""
        if isinstance(data, dict):
            if 'list' in data and isinstance(data['list'], list) and len(data['list']) > 0:
                if isinstance(data['list'][0], dict) and 'code' in data['list'][0]:
                    data['list'] = self.process_event_list(data['list'])
                    # Запрещаем глобальную замену строк внутри обработанных блоков событий
                    skip_exact = True

            return {k: self.walk_json(v, skip_exact) for k, v in data.items()}
        elif isinstance(data, list):
            return [self.walk_json(item, skip_exact) for item in data]
        elif isinstance(data, str):
            return self.patch_string(data, skip_exact)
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

        # Выводим лог непереведенных строк в файл
        if self.untranslated_log:
            log_path = os.path.join(input_dir, "untranslated_log.txt")
            with open(log_path, 'w', encoding='utf-8') as f:
                f.write("ФРАЗИ, ЯКІ ЗАЛИШИЛИСЬ НА АНГЛІЙСЬКІЙ (Не знайдені в базі):\n")
                f.write("=" * 60 + "\n\n")
                for item in sorted(self.untranslated_log):
                    f.write(f">>>\n{item}\n<<<\n\n")

            print(f"\n[!] Знайдено неперекладених англійських фраз: {len(self.untranslated_log)}")
            print(f"[!] Детальний звіт збережено у: {log_path}")


if __name__ == "__main__":
    current_dir = os.path.dirname(os.path.abspath(__file__))
    db_file = os.path.join(current_dir, "translation_db.json")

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