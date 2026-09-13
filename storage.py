# -*- coding: utf-8 -*-
"""
設定(config.json)の保存/読み込みと、生徒データのCSV入出力
"""
from __future__ import annotations
import csv
import json
import os
from dataclasses import asdict
from typing import Optional

from logic import Criterion, TotalRule

CONFIG_FILENAME = "config.json"

DEFAULT_CRITERIA = [
    Criterion(name="思考力・判断力", a_threshold=70, b_threshold=50),
    Criterion(name="知識・技能", a_threshold=70, b_threshold=50),
    Criterion(name="主体的に学習に取り組む態度", a_threshold=70, b_threshold=50),
]

DEFAULT_TOTAL_RULES: list[TotalRule] = []
DEFAULT_GRADE = 3


def get_config_path(base_dir: str) -> str:
    return os.path.join(base_dir, CONFIG_FILENAME)


def load_config(base_dir: str) -> dict:
    """
    config.jsonを読み込む。存在しない場合はデフォルト値を返す。
    戻り値: {"criteria": [Criterion,...], "total_rules": [TotalRule,...], "default_grade": int}
    """
    path = get_config_path(base_dir)
    if not os.path.exists(path):
        return {
            "criteria": list(DEFAULT_CRITERIA),
            "total_rules": list(DEFAULT_TOTAL_RULES),
            "default_grade": DEFAULT_GRADE,
        }
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    criteria = [Criterion(**c) for c in raw.get("criteria", [])]
    total_rules = [TotalRule(**r) for r in raw.get("total_rules", [])]
    default_grade = raw.get("default_grade", DEFAULT_GRADE)
    if not criteria:
        criteria = list(DEFAULT_CRITERIA)
    return {"criteria": criteria, "total_rules": total_rules, "default_grade": default_grade}


def save_config(
    base_dir: str,
    criteria: list[Criterion],
    total_rules: list[TotalRule],
    default_grade: Optional[int],
) -> None:
    path = get_config_path(base_dir)
    data = {
        "criteria": [asdict(c) for c in criteria],
        "total_rules": [asdict(r) for r in total_rules],
        "default_grade": default_grade,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ---- 生徒データのCSV入出力 ----
# CSVの列: 学籍番号, 生徒名, <観点1名>, <観点2名>, ...
# 観点名の列は、設定してある観点名と一致させることで、観点の増減に対応する。

ID_COL = "学籍番号"
NAME_COL = "生徒名"


def import_students_csv(filepath: str, criteria: list[Criterion]) -> tuple[list[dict], list[str]]:
    """
    CSVを読み込み、生徒データのリストを返す。
    戻り値: (students, warnings)
    students の各要素: {"student_id": str, "name": str, "scores": {観点名: float}}
    warnings: 見つからなかった観点名などの警告メッセージ一覧
    """
    criterion_names = [c.name for c in criteria]
    students: list[dict] = []
    warnings: list[str] = []

    # 文字コード自動判定（UTF-8 → ダメならShift_JIS/CP932）
    encodings_to_try = ["utf-8-sig", "cp932"]
    last_error = None
    rows = None
    for enc in encodings_to_try:
        try:
            with open(filepath, "r", encoding=enc, newline="") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                fieldnames = reader.fieldnames or []
            break
        except UnicodeDecodeError as e:
            last_error = e
            continue
    if rows is None:
        raise ValueError(f"CSVの文字コードを判別できませんでした: {last_error}")

    missing_cols = [name for name in criterion_names if name not in fieldnames]
    if missing_cols:
        warnings.append(
            "CSVに次の観点の列が見つかりませんでした（該当観点は空欄として扱います）: "
            + ", ".join(missing_cols)
        )
    if ID_COL not in fieldnames or NAME_COL not in fieldnames:
        raise ValueError(f"CSVに必須の列「{ID_COL}」「{NAME_COL}」が見つかりません。")

    for row in rows:
        scores: dict[str, float] = {}
        for name in criterion_names:
            raw_val = row.get(name, "")
            if raw_val is None or str(raw_val).strip() == "":
                continue
            try:
                scores[name] = float(raw_val)
            except ValueError:
                warnings.append(
                    f"{row.get(ID_COL, '?')} の「{name}」の値「{raw_val}」を数値として読み込めませんでした。"
                )
        students.append(
            {
                "student_id": row.get(ID_COL, ""),
                "name": row.get(NAME_COL, ""),
                "scores": scores,
            }
        )
    return students, warnings


def export_students_csv(
    filepath: str,
    students: list[dict],
    criteria: list[Criterion],
) -> None:
    """
    生徒データ(素点・観点別ABC・5段階評定込み)をCSVに出力する。
    students の各要素には "abc" (観点名->ABC) と "grade" (5段階評定) が
    含まれている想定（未評価ならNoneでよい）。
    Excelでそのまま開けるようにShift_JIS(cp932)で出力する。
    """
    criterion_names = [c.name for c in criteria]
    fieldnames = (
        [ID_COL, NAME_COL]
        + criterion_names
        + [f"{name}(評価)" for name in criterion_names]
        + ["5段階評定"]
    )
    with open(filepath, "w", encoding="cp932", newline="", errors="replace") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for s in students:
            row = {ID_COL: s.get("student_id", ""), NAME_COL: s.get("name", "")}
            scores = s.get("scores", {})
            abc = s.get("abc", {})
            for name in criterion_names:
                row[name] = scores.get(name, "")
                row[f"{name}(評価)"] = abc.get(name, "")
            row["5段階評定"] = s.get("grade", "")
            writer.writerow(row)
