# -*- coding: utf-8 -*-
"""
成績評価ツール（デスクトップアプリ）
- 設定タブ：観点別ルール(A/Bのしきい値)、トータルルール(A/B/Cの個数→5段階評定)
- 評価タブ：CSV読み込み/手入力、評価実行、CSV出力

標準ライブラリのみで動作します（追加インストール不要）。
"""
from __future__ import annotations
import os
import sys
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from logic import Criterion, TotalRule, evaluate_student
from storage import load_config, save_config, import_students_csv, export_students_csv


def get_base_dir() -> str:
    """exe化した場合でも、exeと同じフォルダにconfig.jsonを置くためのパス取得"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


class SettingsTab(ttk.Frame):
    """設定タブ：観点別ルール + トータルルール"""

    def __init__(self, master, app: "App"):
        super().__init__(master, padding=12)
        self.app = app
        self.criterion_rows: list[dict] = []  # {"frame", "name_var", "a_var", "b_var"}
        self.total_rule_rows: list[dict] = []  # {"frame", "a_var", "b_var", "c_var", "grade_var"}

        self._build_criteria_section()
        self._build_total_rule_section()
        self._build_save_bar()

    # ---------- 観点別ルール ----------
    def _build_criteria_section(self):
        box = ttk.LabelFrame(self, text="① 観点別ルール（観点ごとのA・Bのしきい値）", padding=10)
        box.pack(fill="x", pady=(0, 10))

        header = ttk.Frame(box)
        header.pack(fill="x")
        ttk.Label(header, text="観点名", width=28).grid(row=0, column=0, padx=4)
        ttk.Label(header, text="A: 以上", width=10).grid(row=0, column=1, padx=4)
        ttk.Label(header, text="B: 以上", width=10).grid(row=0, column=2, padx=4)
        ttk.Label(header, text="C: それ未満", width=12).grid(row=0, column=3, padx=4)

        self.criteria_list_frame = ttk.Frame(box)
        self.criteria_list_frame.pack(fill="x", pady=(4, 4))

        ttk.Button(box, text="＋ 観点を追加", command=self.add_criterion_row).pack(anchor="w")

    def add_criterion_row(self, name="新しい観点", a=70, b=50):
        row_frame = ttk.Frame(self.criteria_list_frame)
        row_frame.pack(fill="x", pady=2)

        name_var = tk.StringVar(value=name)
        a_var = tk.StringVar(value=str(a))
        b_var = tk.StringVar(value=str(b))

        ttk.Entry(row_frame, textvariable=name_var, width=28).grid(row=0, column=0, padx=4)
        ttk.Entry(row_frame, textvariable=a_var, width=10).grid(row=0, column=1, padx=4)
        ttk.Entry(row_frame, textvariable=b_var, width=10).grid(row=0, column=2, padx=4)
        c_label = ttk.Label(row_frame, text="(Bのしきい値未満)", width=16)
        c_label.grid(row=0, column=3, padx=4)

        row = {"frame": row_frame, "name_var": name_var, "a_var": a_var, "b_var": b_var}

        def remove():
            row_frame.destroy()
            self.criterion_rows.remove(row)

        ttk.Button(row_frame, text="削除", command=remove, width=6).grid(row=0, column=4, padx=4)

        self.criterion_rows.append(row)

    def get_criteria(self) -> list[Criterion]:
        result = []
        for row in self.criterion_rows:
            name = row["name_var"].get().strip()
            if not name:
                continue
            try:
                a_val = float(row["a_var"].get())
                b_val = float(row["b_var"].get())
            except ValueError:
                raise ValueError(f"観点「{name}」のしきい値は数値で入力してください。")
            result.append(Criterion(name=name, a_threshold=a_val, b_threshold=b_val))
        return result

    def set_criteria(self, criteria: list[Criterion]):
        for row in list(self.criterion_rows):
            row["frame"].destroy()
        self.criterion_rows.clear()
        for c in criteria:
            self.add_criterion_row(c.name, c.a_threshold, c.b_threshold)

    # ---------- トータルルール ----------
    def _build_total_rule_section(self):
        box = ttk.LabelFrame(
            self,
            text="② トータルルール（A・B・Cの個数の組み合わせ → 5段階評定）",
            padding=10,
        )
        box.pack(fill="x", pady=(0, 10))
        ttk.Label(
            box,
            text="どの観点がA/B/Cかは見ず、個数の組み合わせだけで評定を決めます。",
            foreground="#666666",
        ).pack(anchor="w", pady=(0, 6))

        header = ttk.Frame(box)
        header.pack(fill="x")
        ttk.Label(header, text="Aの数", width=8).grid(row=0, column=0, padx=4)
        ttk.Label(header, text="Bの数", width=8).grid(row=0, column=1, padx=4)
        ttk.Label(header, text="Cの数", width=8).grid(row=0, column=2, padx=4)
        ttk.Label(header, text="→ 評定", width=8).grid(row=0, column=3, padx=4)

        self.total_rule_list_frame = ttk.Frame(box)
        self.total_rule_list_frame.pack(fill="x", pady=(4, 4))

        ttk.Button(box, text="＋ ルールを追加", command=self.add_total_rule_row).pack(anchor="w")

        default_frame = ttk.Frame(box)
        default_frame.pack(fill="x", pady=(8, 0))
        ttk.Label(default_frame, text="⚠ 上記のどれにも一致しない場合の評定：").pack(side="left")
        self.default_grade_var = tk.StringVar(value="3")
        ttk.Combobox(
            default_frame,
            textvariable=self.default_grade_var,
            values=["1", "2", "3", "4", "5"],
            width=4,
            state="readonly",
        ).pack(side="left", padx=6)

    def add_total_rule_row(self, a=0, b=0, c=0, grade=3):
        row_frame = ttk.Frame(self.total_rule_list_frame)
        row_frame.pack(fill="x", pady=2)

        a_var = tk.StringVar(value=str(a))
        b_var = tk.StringVar(value=str(b))
        c_var = tk.StringVar(value=str(c))
        grade_var = tk.StringVar(value=str(grade))

        ttk.Spinbox(row_frame, from_=0, to=99, textvariable=a_var, width=6).grid(row=0, column=0, padx=4)
        ttk.Spinbox(row_frame, from_=0, to=99, textvariable=b_var, width=6).grid(row=0, column=1, padx=4)
        ttk.Spinbox(row_frame, from_=0, to=99, textvariable=c_var, width=6).grid(row=0, column=2, padx=4)
        ttk.Combobox(
            row_frame, textvariable=grade_var, values=["1", "2", "3", "4", "5"], width=4, state="readonly"
        ).grid(row=0, column=3, padx=4)

        row = {"frame": row_frame, "a_var": a_var, "b_var": b_var, "c_var": c_var, "grade_var": grade_var}

        def remove():
            row_frame.destroy()
            self.total_rule_rows.remove(row)

        ttk.Button(row_frame, text="削除", command=remove, width=6).grid(row=0, column=4, padx=4)

        self.total_rule_rows.append(row)

    def get_total_rules(self) -> list[TotalRule]:
        result = []
        for row in self.total_rule_rows:
            try:
                a = int(row["a_var"].get())
                b = int(row["b_var"].get())
                c = int(row["c_var"].get())
                grade = int(row["grade_var"].get())
            except ValueError:
                raise ValueError("トータルルールのA・B・Cの数、評定は整数で入力してください。")
            result.append(TotalRule(a_count=a, b_count=b, c_count=c, grade=grade))
        return result

    def get_default_grade(self) -> int:
        return int(self.default_grade_var.get())

    def set_total_rules(self, total_rules: list[TotalRule], default_grade: int):
        for row in list(self.total_rule_rows):
            row["frame"].destroy()
        self.total_rule_rows.clear()
        for r in total_rules:
            self.add_total_rule_row(r.a_count, r.b_count, r.c_count, r.grade)
        self.default_grade_var.set(str(default_grade))

    # ---------- 保存 ----------
    def _build_save_bar(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(4, 0))
        ttk.Button(bar, text="設定を保存", command=self.save_settings).pack(side="right")

    def save_settings(self):
        try:
            criteria = self.get_criteria()
            if not criteria:
                messagebox.showerror("エラー", "観点を1つ以上設定してください。")
                return
            total_rules = self.get_total_rules()
            default_grade = self.get_default_grade()
        except ValueError as e:
            messagebox.showerror("入力エラー", str(e))
            return

        # A+B+C の合計が観点数と一致するかチェック（警告のみ、保存は可能）
        n = len(criteria)
        mismatched = [
            r for r in total_rules if (r.a_count + r.b_count + r.c_count) != n
        ]
        if mismatched:
            msg = (
                f"観点数は{n}個ですが、A+B+Cの合計が{n}にならないルールがあります。\n"
                "そのまま保存しますか？（該当ルールは一致しなくなる可能性があります）"
            )
            if not messagebox.askyesno("確認", msg):
                return

        save_config(self.app.base_dir, criteria, total_rules, default_grade)
        self.app.criteria = criteria
        self.app.total_rules = total_rules
        self.app.default_grade = default_grade
        self.app.evaluation_tab.on_criteria_changed()
        messagebox.showinfo("保存完了", "設定を保存しました。")


class EvaluationTab(ttk.Frame):
    """評価タブ：CSV入出力、手入力、評価実行

    表はttk.Treeviewで作っている。理由：
    - 列の境目をドラッグして幅を自由に調整できる（観点名が長くても切れない）
    - 列が多くなっても横スクロールできる
    - 行が多くなっても表示が軽い
    """

    RESULT_COL = "result"
    GRADE_COL = "grade"
    ID_COL = "student_id"
    NAME_COL = "name"

    def __init__(self, master, app: "App"):
        super().__init__(master, padding=(12, 12, 12, 12))
        self.app = app
        self._last_criterion_names: list[str] = []
        self._last_students: list[dict] | None = None
        self._edit_entry: tk.Widget | None = None
        self._edit_commit = None  # 編集中セルを確定させるための関数

        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        self._build_toolbar()
        self._build_table_area()
        self._rebuild_columns()

    def _build_toolbar(self):
        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Button(bar, text="CSV読み込み", command=self.import_csv).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="行を追加（手入力）", command=lambda: self.add_student_row()).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(bar, text="選択した行を削除", command=self.remove_selected_rows).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(bar, text="全ての行を削除", command=self.clear_rows).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="評価を実行", command=self.run_evaluation).pack(side="right", padx=(6, 0))
        ttk.Button(bar, text="CSV出力", command=self.export_csv).pack(side="right")

    def _build_table_area(self):
        # 表本体 + 縦横スクロールバーを、余白なくウィンドウいっぱいに広げる
        table_container = ttk.Frame(self)
        table_container.grid(row=1, column=0, sticky="nsew")
        table_container.rowconfigure(0, weight=1)
        table_container.columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(table_container, show="headings", selectmode="extended")
        vsb = ttk.Scrollbar(table_container, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(table_container, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        self.tree.bind("<Double-1>", self._on_double_click)

    # ---------- 列構成（観点の増減に連動） ----------
    def _score_col_id(self, index: int) -> str:
        return f"score_{index}"

    def _rebuild_columns(self, preserve_rows: bool = False):
        """観点の構成に合わせて列を作り直す。preserve_rows=Trueなら既存行のデータを引き継ぐ。"""
        import tkinter.font as tkfont

        criteria = self.app.criteria
        new_names = [c.name for c in criteria]

        old_rows_data = []
        if preserve_rows:
            old_rows_data = self._extract_all_rows()

        for w in self.tree.get_children():
            self.tree.delete(w)

        score_ids = [self._score_col_id(i) for i in range(len(criteria))]
        self.columns = [self.ID_COL, self.NAME_COL] + score_ids + [self.RESULT_COL, self.GRADE_COL]
        self.tree["columns"] = self.columns

        font = tkfont.nametofont("TkDefaultFont")

        def col_width(text: str, minimum: int = 90) -> int:
            return max(minimum, font.measure(text) + 30)

        self.tree.heading(self.ID_COL, text="学籍番号")
        self.tree.column(self.ID_COL, width=col_width("学籍番号", 90), minwidth=70, anchor="center", stretch=False)

        self.tree.heading(self.NAME_COL, text="生徒名")
        self.tree.column(self.NAME_COL, width=col_width("生徒名", 110), minwidth=80, anchor="w", stretch=False)

        for i, name in enumerate(new_names):
            cid = score_ids[i]
            self.tree.heading(cid, text=name)
            self.tree.column(cid, width=col_width(name, 100), minwidth=70, anchor="center", stretch=False)

        result_text = "観点別評価"
        self.tree.heading(self.RESULT_COL, text=result_text)
        result_width = max(160, 26 * max(len(new_names), 1) + 40)
        self.tree.column(self.RESULT_COL, width=result_width, minwidth=100, anchor="center", stretch=False)

        self.tree.heading(self.GRADE_COL, text="評定")
        self.tree.column(self.GRADE_COL, width=col_width("評定", 70), minwidth=60, anchor="center", stretch=False)

        self._last_criterion_names = new_names

        if preserve_rows:
            for d in old_rows_data:
                scores = {}
                for name in new_names:
                    raw = d["scores_raw"].get(name, "")
                    if raw != "":
                        try:
                            scores[name] = float(raw)
                        except ValueError:
                            pass
                self.add_student_row(d["student_id"], d["name"], scores)

    def on_criteria_changed(self):
        """設定タブで観点が保存されたときに呼ばれる。列を作り直し、既存データは引き継ぐ。"""
        new_names = [c.name for c in self.app.criteria]
        if new_names == self._last_criterion_names:
            return
        self._commit_pending_edit()
        self._rebuild_columns(preserve_rows=True)

    # ---------- 行の追加・取得 ----------
    def add_student_row(self, student_id="", name="", scores: dict | None = None):
        scores = scores or {}
        names = [c.name for c in self.app.criteria]
        score_values = [str(scores.get(n, "")) if scores.get(n, "") != "" else "" for n in names]
        values = [student_id, name] + score_values + ["", ""]
        self.tree.insert("", "end", values=values)

    def _extract_all_rows(self) -> list[dict]:
        names = self._last_criterion_names
        rows = []
        for item in self.tree.get_children():
            values = self.tree.item(item, "values")
            student_id = values[0] if len(values) > 0 else ""
            name = values[1] if len(values) > 1 else ""
            scores_raw = {}
            for i, cname in enumerate(names):
                idx = 2 + i
                scores_raw[cname] = values[idx] if idx < len(values) else ""
            rows.append({"student_id": student_id, "name": name, "scores_raw": scores_raw})
        return rows

    def remove_selected_rows(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("お知らせ", "削除したい行を選択してください。")
            return
        for item in selected:
            self.tree.delete(item)

    def clear_rows(self):
        if not self.tree.get_children():
            return
        if not messagebox.askyesno("確認", "表示中の全ての行を削除します。よろしいですか？"):
            return
        for item in self.tree.get_children():
            self.tree.delete(item)

    # ---------- セルのインライン編集 ----------
    def _commit_pending_edit(self):
        if self._edit_entry is not None and self._edit_entry.winfo_exists() and self._edit_commit:
            self._edit_commit()

    def _on_double_click(self, event):
        region = self.tree.identify("region", event.x, event.y)
        if region != "cell":
            return
        row_id = self.tree.identify_row(event.y)
        col_ref = self.tree.identify_column(event.x)
        if not row_id or not col_ref:
            return
        col_index = int(col_ref.replace("#", "")) - 1
        if col_index < 0 or col_index >= len(self.columns):
            return
        col_name = self.columns[col_index]
        if col_name in (self.RESULT_COL, self.GRADE_COL):
            return  # 評価結果は自動算出なので編集不可

        bbox = self.tree.bbox(row_id, col_ref)
        if not bbox:
            return
        x, y, width, height = bbox
        current_value = self.tree.set(row_id, col_name)

        entry = ttk.Entry(self.tree)
        entry.insert(0, current_value)
        entry.select_range(0, "end")
        entry.place(x=x, y=y, width=width, height=height)
        entry.focus_set()
        self._edit_entry = entry

        def commit(event=None):
            if entry.winfo_exists():
                self.tree.set(row_id, col_name, entry.get())
                entry.destroy()
            self._edit_entry = None
            self._edit_commit = None

        def cancel(event=None):
            entry.destroy()
            self._edit_entry = None
            self._edit_commit = None

        self._edit_commit = commit
        entry.bind("<Return>", commit)
        entry.bind("<KP_Enter>", commit)
        entry.bind("<FocusOut>", commit)
        entry.bind("<Escape>", cancel)

    # ---------- CSV入出力・評価実行 ----------
    def import_csv(self):
        filepath = filedialog.askopenfilename(
            title="生徒データCSVを選択", filetypes=[("CSVファイル", "*.csv"), ("すべてのファイル", "*.*")]
        )
        if not filepath:
            return
        try:
            students, warnings = import_students_csv(filepath, self.app.criteria)
        except Exception as e:
            messagebox.showerror("読み込みエラー", str(e))
            return
        for s in students:
            self.add_student_row(s["student_id"], s["name"], s["scores"])
        if warnings:
            messagebox.showwarning("読み込み時の警告", "\n".join(warnings))
        messagebox.showinfo("読み込み完了", f"{len(students)}件のデータを読み込みました。")

    def _collect_students(self) -> list[dict]:
        self._commit_pending_edit()
        names = [c.name for c in self.app.criteria]
        students = []
        for item in self.tree.get_children():
            values = self.tree.item(item, "values")
            student_id = values[0] if len(values) > 0 else ""
            name = values[1] if len(values) > 1 else ""
            scores = {}
            for i, cname in enumerate(names):
                raw = str(values[2 + i]).strip() if (2 + i) < len(values) else ""
                if raw == "":
                    continue
                try:
                    scores[cname] = float(raw)
                except ValueError:
                    raise ValueError(f"{student_id}（{name}）の「{cname}」の値が数値ではありません: {raw}")
            students.append({"item": item, "student_id": student_id, "name": name, "scores": scores})
        return students

    def run_evaluation(self):
        if not self.app.criteria:
            messagebox.showerror("エラー", "先に設定タブで観点を設定してください。")
            return
        try:
            students = self._collect_students()
        except ValueError as e:
            messagebox.showerror("入力エラー", str(e))
            return

        for s in students:
            abc, grade = evaluate_student(
                s["scores"], self.app.criteria, self.app.total_rules, self.app.default_grade
            )
            s["abc"] = abc
            s["grade"] = grade
            abc_text = " / ".join(abc.get(c.name, "-") for c in self.app.criteria)
            self.tree.set(s["item"], self.RESULT_COL, abc_text)
            self.tree.set(s["item"], self.GRADE_COL, str(grade) if grade is not None else "-")

        self._last_students = students
        messagebox.showinfo("評価完了", f"{len(students)}件を評価しました。")

    def export_csv(self):
        if not self._last_students:
            if not messagebox.askyesno(
                "確認", "まだ「評価を実行」していません。評価せずに素点のみ出力しますか？"
            ):
                return
            try:
                students = self._collect_students()
            except ValueError as e:
                messagebox.showerror("入力エラー", str(e))
                return
        else:
            students = self._last_students

        filepath = filedialog.asksaveasfilename(
            title="出力先を選択",
            defaultextension=".csv",
            filetypes=[("CSVファイル", "*.csv")],
        )
        if not filepath:
            return
        try:
            export_students_csv(filepath, students, self.app.criteria)
        except Exception as e:
            messagebox.showerror("出力エラー", str(e))
            return
        messagebox.showinfo("出力完了", "CSVを出力しました。")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("成績評価ツール")
        self.geometry("1200x780")
        self.minsize(900, 560)
        # 起動時はできるだけ画面いっぱいに表示する（OSによって対応状況が異なるため両方試す）
        try:
            self.state("zoomed")  # Windows / 一部Linux
        except tk.TclError:
            try:
                self.attributes("-zoomed", True)  # 一部のLinux環境
            except tk.TclError:
                pass

        self.base_dir = get_base_dir()
        cfg = load_config(self.base_dir)
        self.criteria: list[Criterion] = cfg["criteria"]
        self.total_rules: list[TotalRule] = cfg["total_rules"]
        self.default_grade: int = cfg["default_grade"]

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True)

        self.settings_tab = SettingsTab(notebook, self)
        self.evaluation_tab = EvaluationTab(notebook, self)
        notebook.add(self.settings_tab, text="設定タブ")
        notebook.add(self.evaluation_tab, text="評価タブ")

        self.settings_tab.set_criteria(self.criteria)
        self.settings_tab.set_total_rules(self.total_rules, self.default_grade)


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()