import json
import re
import os
import ollama


class LocalTranslator:
    def __init__(self, db_path):
        self.db_path = db_path
        with open(db_path, 'r', encoding='utf-8') as f:
            self.tm = json.load(f)

        # Регулярний вираз для маскування тегів RPG Maker
        self.tag_pattern = re.compile(r'\\[a-zA-Z]+(?:\[\d+\])?')

    def freeze_tags(self, text):
        tags = []
        def replacer(match):
            tags.append(match.group(0))
            # Більше не додаємо штучні пробіли навколо маски
            return f"__T{len(tags)-1}__"
        masked_text = re.sub(self.tag_pattern, replacer, text)
        return masked_text, tags

    def unfreeze_tags(self, translated_text, tags):
        """Повертає ігрові теги, ідеально зберігаючи оригінальні відступи"""
        for i, tag in enumerate(tags):
            # Використовуємо просту заміну тексту, яка не чіпає сусідні пробіли
            translated_text = translated_text.replace(f"__T{i}__", tag)
        return translated_text.strip()

    def translate_text(self, text):
        """Звернення до локальної моделі через Ollama із захистом від галлюцинацій"""
        system_prompt = (
            "You are an expert video game localizer translating an RPG from English to Ukrainian. "
            "Your translations must be natural, context-aware, and use standard RPG terminology. "
            "CRITICAL RULES: "
            "1. Preserve ALL special placeholders, tags, and symbols EXACTLY as they are (e.g., __T0__, \\ca, \\n[1], \\{, \\}). "
            "2. Do NOT add or remove spaces around placeholders. "
            "3. Output ONLY the translated Ukrainian text. No explanations, no quotes. "
            "4. STRICT GLOSSARY - You MUST use these exact translations: "
            "- Stats: STR = STR, VIT = VIT, INT = INT, RES = RES, AGI = AGI, HP = HP, BP = BP, CP = CP. "
            "- Combat: Evasion = Ухилення, Accuracy = Точність, Critical Hit = Критичний удар, Cooldown = Перезарядка, Buff = Баф, Debuff = Дебаф, Synergy = Синергія, Shield = Щит. "
            "- Status Effects: Poison = Отрута, Headache = Головний біль, Stun = Оглушення. "
            "- Lore: Divine Dragon = Божественний Дракон, Calamity Dragon = Дракон Катаклізму, Dragon Folk = Народ Драконів, Catastrophe = Катастрофа, World's Doom = Кінець Світу, Star's Blessing = Благословення Зірки, Dragon's Discipline = Дисципліна Дракона, Ouroboros = Уроборос. "
            "- Skill Types: Horn = Роги, Claw = Кігті, Fang = Ікла, Roar = Рев, Scale = Луска, Wing = Крила, Tail = Хвіст. "
            "- Personalities: WILD = БУЙНИЙ, RULE = ПОРЯДОК. "
            "- UI & Mechanics: Compendium = Довідник, Skill Inspiration = Осяяння навичок."
        )

        try:
            # Добавлена температура (0.3 для строгости) и лимит токенов (num_predict)
            response = ollama.chat(model='qwen2.5:14b', messages=[
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': text}
            ], options={
                'temperature': 0.3,
                'num_predict': 300  # Жестко обрывает генерацию, если модель зациклилась
            })

            result = response['message']['content'].strip()

            # Проверка на галлюцинации и зацикливание
            if "_ERRORREFERENCE" in result or len(result) > len(text) * 5 + 100:
                print(f"\n[!] Модель видала помилку на тексті. Залишаємо оригінал.")
                return text  # Возвращаем английский оригинал

            return result

        except Exception as e:
            print(f"\n[-] Помилка підключення до Ollama: {e}")
            return text

    def run(self):
        empty_keys = [k for k, v in self.tm.items() if v.get('status') == 'empty']
        total = len(empty_keys)

        if total == 0:
            print("Усі рядки вже перекладені!")
            return

        print(f"Починаємо локальний переклад {total} рядків (Ollama: qwen2.5:14b)...")

        count = 0
        for key in empty_keys:
            try:
                masked_text, tags = self.freeze_tags(key)

                # Перекладаємо лише якщо є текст окрім масок
                if masked_text.replace("_", "").strip():
                    translated_masked = self.translate_text(masked_text)
                    final_text = self.unfreeze_tags(translated_masked, tags)
                else:
                    final_text = self.unfreeze_tags(masked_text, tags)

                self.tm[key]['translation'] = final_text
                self.tm[key]['status'] = 'draft'

                count += 1
                # Виводимо прогрес у реальному часі
                print(f"[{count}/{total}] {final_text}")

                # Зберігаємо прогрес кожні 20 рядків
                if count % 20 == 0:
                    self.save_db()

            except Exception as e:
                print(f"\n[-] Помилка локального перекладу: {e}")
                self.save_db()
                break

        self.save_db()
        print("\nЛокальний переклад завершено!")

    def save_db(self):
        with open(self.db_path, 'w', encoding='utf-8') as f:
            json.dump(self.tm, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    db_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../translation_db.json")
    if os.path.exists(db_file):
        app = LocalTranslator(db_file)
        app.run()
    else:
        print("Файл translation_db.json не знайдено.")