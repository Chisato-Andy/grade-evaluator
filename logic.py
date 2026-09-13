# -*- coding: utf-8 -*-
"""
評価ロジック（GUIに依存しない部分）
- 観点別の素点 → A/B/C 判定
- A/B/Cの個数の組み合わせ → 5段階評定 判定
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Criterion:
    """観点別ルール（1つの観点）"""
    name: str
    a_threshold: float  # この点数以上ならA
    b_threshold: float  # この点数以上ならB（a_threshold未満）。これ未満ならC


@dataclass
class TotalRule:
    """A・B・Cの個数の組み合わせ→5段階評定"""
    a_count: int
    b_count: int
    c_count: int
    grade: int


def classify_score(score: float, criterion: Criterion) -> str:
    """1つの観点の素点からA/B/Cを判定する"""
    if score >= criterion.a_threshold:
        return "A"
    elif score >= criterion.b_threshold:
        return "B"
    else:
        return "C"


def evaluate_criteria(scores: dict[str, float], criteria: list[Criterion]) -> dict[str, str]:
    """
    観点ごとの素点の辞書 {観点名: 点数} を受け取り、
    観点ごとのABC判定 {観点名: "A"/"B"/"C"} を返す。
    scoresに存在しない観点はスキップする（欠損値扱い）。
    """
    result: dict[str, str] = {}
    for c in criteria:
        if c.name not in scores or scores[c.name] is None:
            continue
        result[c.name] = classify_score(scores[c.name], c)
    return result


def total_grade(
    abc_values: list[str],
    total_rules: list[TotalRule],
    default_grade: Optional[int],
) -> Optional[int]:
    """
    観点別ABC判定のリスト（例: ["A","A","B"]）から
    Aの数・Bの数・Cの数を数え、一致するTotalRuleの評定を返す。
    一致するルールがなければdefault_gradeを返す（未設定ならNone）。
    """
    a = abc_values.count("A")
    b = abc_values.count("B")
    c = abc_values.count("C")
    for rule in total_rules:
        if rule.a_count == a and rule.b_count == b and rule.c_count == c:
            return rule.grade
    return default_grade


def evaluate_student(
    scores: dict[str, float],
    criteria: list[Criterion],
    total_rules: list[TotalRule],
    default_grade: Optional[int],
) -> tuple[dict[str, str], Optional[int]]:
    """1人分の観点別ABC判定と5段階評定をまとめて返す"""
    abc = evaluate_criteria(scores, criteria)
    grade = total_grade(list(abc.values()), total_rules, default_grade)
    return abc, grade
