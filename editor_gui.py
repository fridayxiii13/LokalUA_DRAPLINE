import json
import re
import os
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from collections import Counter

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


class TranslationEditor(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("LokalUA - Translation Editor")
        self.geometry("1200x750")

        self.db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "translation_db.json")
        self.tm = {}
        self.keys_list = []
        self.current_key = None
        self.tag_pattern = re.compile(r'\\[a-zA-Z]+(?:\[\d+\])?')

        self.load_db()
        self.setup_ui()
        self.setup_cyrillic_shortcuts()
        self.populate_list()

    def load_db(self):
        if os.path.exists(self.db_path):
            with open(self.db_path, 'r', encoding='utf-8') as f:
                self.tm = json.load(f)
            self.keys_list = list(self.tm.keys())

    def save_db(self):
        with open(self.db_path, 'w', encoding='utf-8') as f:
            json.dump(self.tm, f, ensure_ascii=False, indent=2)

    def setup_cyrillic_shortcuts(self):
        # Слухаємо натискання з затиснутим Control на рівні головного вікна
        self.bind('<Control-KeyPress>', self.handle_shortcut)

    def handle_shortcut(self, event):
        try:
            if event.keycode == 67:  # Ctrl+C / Ctrl+С
                event.widget.event_generate('<<Copy>>')
                return "break"
            elif event.keycode == 86:  # Ctrl+V / Ctrl+М
                event.widget.event_generate('<<Paste>>')
                return "break"
            elif event.keycode == 88:  # Ctrl+X / Ctrl+Ч
                event.widget.event_generate('<<Cut>>')
                return "break"
            elif event.keycode == 65:  # Ctrl+A / Ctrl+Ф
                event.widget.tag_add("sel", "1.0", "end")
                return "break"
            elif event.keycode == 90:  # Ctrl+Z / Ctrl+Я
                event.widget.event_generate('<<Undo>>')
                return "break"
        except Exception:
            pass

    def setup_ui(self):
        self.paned_window = tk.PanedWindow(self, orient=tk.HORIZONTAL, bg="#2b2b2b", bd=0, sashwidth=6,
                                           sashrelief="flat")
        self.paned_window.pack(fill="both", expand=True, padx=10, pady=10)

        # Ліва панель
        self.left_panel = ctk.CTkFrame(self.paned_window, width=350)
        self.paned_window.add(self.left_panel, minsize=250)

        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", self.filter_list)
        self.search_entry = ctk.CTkEntry(self.left_panel, textvariable=self.search_var,
                                         placeholder_text="Пошук (оригінал, переклад, коментар, статус)...")
        self.search_entry.pack(fill="x", padx=10, pady=10)

        self.listbox = tk.Listbox(self.left_panel, bg="#2b2b2b", fg="white", selectbackground="#1f538d",
                                  highlightthickness=0, borderwidth=0, font=("Consolas", 11), exportselection=False)
        self.listbox.pack(fill="both", expand=True, padx=10, pady=(0, 5))
        self.listbox.bind("<<ListboxSelect>>", self.on_select)

        self.btn_add_new = ctk.CTkButton(self.left_panel, text="+ Додати нову фразу", fg_color="#28a745",
                                         hover_color="#218838", command=self.open_add_dialog)
        self.btn_add_new.pack(fill="x", padx=10, pady=(0, 10))

        # Права панель
        self.right_panel = ctk.CTkFrame(self.paned_window)
        self.paned_window.add(self.right_panel, minsize=400)

        # Оригінал
        self.lbl_orig = ctk.CTkLabel(self.right_panel, text="Оригінал (Англійська):", font=("Arial", 14, "bold"))
        self.lbl_orig.pack(anchor="w", padx=10, pady=(10, 0))

        self.txt_orig = ctk.CTkTextbox(self.right_panel, height=150)
        self.txt_orig.pack(fill="x", padx=10, pady=5)

        self.btn_copy = ctk.CTkButton(self.right_panel, text="Копіювати весь оригінал", width=180,
                                      command=self.copy_original)
        self.btn_copy.pack(anchor="e", padx=10)

        # Переклад
        self.lbl_trans = ctk.CTkLabel(self.right_panel, text="Переклад (Українська):", font=("Arial", 14, "bold"))
        self.lbl_trans.pack(anchor="w", padx=10, pady=(10, 0))

        self.txt_trans = ctk.CTkTextbox(self.right_panel, height=150)
        self.txt_trans.pack(fill="x", padx=10, pady=5)
        self.txt_trans.bind("<KeyRelease>", self.check_tags)

        self.btn_paste = ctk.CTkButton(self.right_panel, text="Вставити з буфера", width=180,
                                       command=self.paste_translation)
        self.btn_paste.pack(anchor="e", padx=10)

        # Попередження про теги
        self.lbl_tags_warning = ctk.CTkLabel(self.right_panel, text="", text_color="red", font=("Arial", 14, "bold"))
        self.lbl_tags_warning.pack(anchor="w", padx=10, pady=5)

        # Коментар
        self.lbl_comment = ctk.CTkLabel(self.right_panel, text="Особисті нотатки (Коментар):", font=("Arial", 12))
        self.lbl_comment.pack(anchor="w", padx=10, pady=(10, 0))

        self.txt_comment = ctk.CTkTextbox(self.right_panel, height=80, fg_color="#3b3b3b")
        self.txt_comment.pack(fill="x", padx=10, pady=5)

        # Глобальная навигация по базе
        self.nav_frame = ctk.CTkFrame(self.right_panel, fg_color="transparent")
        self.nav_frame.pack(fill="x", padx=10, pady=(10, 0))

        self.btn_prev_global = ctk.CTkButton(self.nav_frame, text="⬅ Попередня в базі", width=140,
                                             command=lambda: self.navigate_global(-1))
        self.btn_prev_global.pack(side="left", padx=5)

        self.btn_next_global = ctk.CTkButton(self.nav_frame, text="Наступна в базі ➡", width=140,
                                             command=lambda: self.navigate_global(1))
        self.btn_next_global.pack(side="right", padx=5)

        # Кнопки дій
        self.action_frame = ctk.CTkFrame(self.right_panel, fg_color="transparent")
        self.action_frame.pack(fill="x", padx=10, pady=20)

        self.btn_save_draft = ctk.CTkButton(self.action_frame, text="Зберегти як Draft", fg_color="#b58d00",
                                            hover_color="#8a6b00", command=lambda: self.save_current("draft"))
        self.btn_save_draft.pack(side="left", padx=5)

        self.btn_approve = ctk.CTkButton(self.action_frame, text="✅ Approve & Next", fg_color="#28a745",
                                         hover_color="#218838", command=lambda: self.save_current("approved"))
        self.btn_approve.pack(side="right", padx=5)

    def open_add_dialog(self):
        dialog = ctk.CTkToplevel(self)
        dialog.title("Нова фраза")

        # Центрування вікна відносно головного
        self.update_idletasks()
        width = 600
        height = 350
        x = self.winfo_x() + (self.winfo_width() // 2) - (width // 2)
        y = self.winfo_y() + (self.winfo_height() // 2) - (height // 2)
        dialog.geometry(f"{width}x{height}+{x}+{y}")

        dialog.attributes("-topmost", True)

        # Дублюємо обробник гарячих клавіш для нового вікна
        dialog.bind('<Control-KeyPress>', self.handle_shortcut)

        dialog.grab_set()

        lbl = ctk.CTkLabel(dialog, text="Введіть оригінальний текст (англійська / японська):",
                           font=("Arial", 14, "bold"))
        lbl.pack(anchor="w", padx=10, pady=(10, 5))

        txt_new = ctk.CTkTextbox(dialog, height=200)
        txt_new.pack(fill="both", expand=True, padx=10, pady=5)
        txt_new.focus()

        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.pack(fill="x", padx=10, pady=10)

        btn_save = ctk.CTkButton(btn_frame, text="Додати в базу", fg_color="#28a745", hover_color="#218838",
                                 command=lambda: self.save_new_phrase(dialog, txt_new))
        btn_save.pack(side="right", padx=5)

        btn_cancel = ctk.CTkButton(btn_frame, text="Скасувати", fg_color="#d9534f", hover_color="#c9302c",
                                   command=dialog.destroy)
        btn_cancel.pack(side="right", padx=5)

    def save_new_phrase(self, dialog, textbox):
        new_key = textbox.get("1.0", "end-1c").strip()

        if not new_key:
            messagebox.showwarning("Помилка", "Текст не може бути порожнім!", parent=dialog)
            return

        if new_key in self.tm:
            messagebox.showinfo("Увага", "Така фраза вже існує в базі! Її буде вибрано у списку.", parent=dialog)
        else:
            self.tm[new_key] = {
                "translation": "",
                "status": "empty",
                "comment": ""
            }
            self.keys_list.append(new_key)
            self.save_db()

        self.search_var.set("")
        self.populate_list()

        if new_key in self.filtered_keys:
            idx = self.filtered_keys.index(new_key)
            self.listbox.selection_clear(0, tk.END)
            self.listbox.selection_set(idx)
            self.listbox.see(idx)
            self.on_select(None)

        dialog.destroy()

    def populate_list(self, filter_text=""):
        self.listbox.delete(0, tk.END)
        self.filtered_keys = []
        filter_lower = filter_text.lower().strip()

        min_len = 0
        if filter_lower.startswith("len>"):
            try:
                min_len = int(filter_lower[4:].strip())
                filter_lower = ""
            except ValueError:
                pass

        for key in self.keys_list:
            if min_len > 0 and len(key) < min_len:
                continue

            data = self.tm[key]
            trans = data.get('translation', '').lower()
            comment = data.get('comment', '').lower()
            status = data.get('status', 'empty').lower()

            if not filter_lower or filter_lower in key.lower() or filter_lower in trans or filter_lower in comment or filter_lower == status:
                self.filtered_keys.append(key)

                marker = "[ ]"
                if status == "approved":
                    marker = "[✓]"
                elif status == "draft":
                    marker = "[~]"
                elif status == "draft_google":
                    marker = "[G]"
                elif status == "tag_error":
                    marker = "[!]"
                elif status == "review":
                    marker = "[?]"

                display_text = f"{marker} {key[:45]}..." if len(key) > 45 else f"{marker} {key}"
                self.listbox.insert(tk.END, display_text)

                idx = self.listbox.size() - 1
                if status == "approved":
                    self.listbox.itemconfig(idx, {'fg': '#8ee59d'})
                elif status == "tag_error":
                    self.listbox.itemconfig(idx, {'fg': '#ff7b7b'})
                elif status == "review":
                    self.listbox.itemconfig(idx, {'fg': '#ffb84d'})
                elif status == "draft_google":
                    self.listbox.itemconfig(idx, {'fg': '#4ba3e3'})
                elif status == "draft":
                    self.listbox.itemconfig(idx, {'fg': '#f0d264'})

    def filter_list(self, *args):
        self.populate_list(self.search_var.get())

    def on_select(self, event):
        selection = self.listbox.curselection()
        if not selection: return

        index = selection[0]
        self.current_key = self.filtered_keys[index]
        self.load_current_key_data()

    def load_current_key_data(self):
        if not self.current_key: return
        data = self.tm[self.current_key]

        self.txt_orig.delete("1.0", "end")
        self.txt_orig.insert("1.0", self.current_key)

        self.txt_trans.delete("1.0", "end")
        self.txt_trans.insert("1.0", data.get("translation", ""))

        self.txt_comment.delete("1.0", "end")
        self.txt_comment.insert("1.0", data.get("comment", ""))

        self.check_tags()

    def navigate_global(self, direction):
        if not self.current_key: return

        try:
            current_idx = self.keys_list.index(self.current_key)
        except ValueError:
            return

        new_idx = current_idx + direction

        if 0 <= new_idx < len(self.keys_list):
            new_key = self.keys_list[new_idx]
            self.current_key = new_key

            if self.search_var.get() != "":
                self.search_var.set("")

            if new_key in self.filtered_keys:
                list_idx = self.filtered_keys.index(new_key)
                self.listbox.selection_clear(0, tk.END)
                self.listbox.selection_set(list_idx)
                self.listbox.see(list_idx)

            self.load_current_key_data()

    def copy_original(self):
        if self.current_key:
            self.clipboard_clear()
            self.clipboard_append(self.current_key)
            self.btn_copy.configure(text="Скопійовано!")
            self.after(1500, lambda: self.btn_copy.configure(text="Копіювати весь оригінал"))

    def paste_translation(self):
        try:
            text = self.clipboard_get()
            self.txt_trans.delete("1.0", "end")
            self.txt_trans.insert("1.0", text)
            self.check_tags()
        except tk.TclError:
            pass

    def check_tags(self, event=None):
        if not self.current_key: return

        orig_text = self.current_key
        trans_text = self.txt_trans.get("1.0", "end-1c")

        orig_tags = Counter(self.tag_pattern.findall(orig_text))
        trans_tags = Counter(self.tag_pattern.findall(trans_text))

        missing = list((orig_tags - trans_tags).elements())
        extra = list((trans_tags - orig_tags).elements())

        warning_msg = ""
        if missing:
            warning_msg += f"⚠️ Пропущені: {', '.join(set(missing))}   "
        if extra:
            warning_msg += f"❌ Зайві: {', '.join(set(extra))}"

        self.lbl_tags_warning.configure(text=warning_msg)

    def save_current(self, status):
        if not self.current_key: return

        trans_text = self.txt_trans.get("1.0", "end-1c").strip()
        comment_text = self.txt_comment.get("1.0", "end-1c").strip()

        self.tm[self.current_key]["translation"] = trans_text
        self.tm[self.current_key]["status"] = status
        self.tm[self.current_key]["comment"] = comment_text

        self.save_db()

        selection = self.listbox.curselection()
        if selection:
            idx = selection[0]
            display_text = self.listbox.get(idx)
            new_marker = "[✓]" if status == "approved" else "[~]"
            self.listbox.delete(idx)
            self.listbox.insert(idx, f"{new_marker}{display_text[3:]}")
            color = '#8ee59d' if status == "approved" else '#f0d264'
            self.listbox.itemconfig(idx, {'fg': color})

            if status == "approved" and idx + 1 < self.listbox.size():
                self.listbox.selection_clear(0, tk.END)
                self.listbox.selection_set(idx + 1)
                self.listbox.see(idx + 1)
                self.on_select(None)


if __name__ == "__main__":
    app = TranslationEditor()
    app.mainloop()