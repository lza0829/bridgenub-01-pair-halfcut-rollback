"""料袋回放：half_pair_ok/ 与 half_pair_torn/ 按对号分袋，十六进制对拍不漂。

每个样张是 对号|甲端|乙端|甲域|乙域|活|错码 的字节级快照（十六进制）。
按 密钥 → 对号 回翻后重算同一串，必须与料袋里的十六进制一字不差。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.modules import 对端半截回滚 as 半截

料袋根 = Path(__file__).resolve().parent.parent.parent / "fixtures"
正例袋 = 料袋根 / "half_pair_ok"
残端袋 = 料袋根 / "half_pair_torn"


def _载(目录: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(目录.glob("*.json"))]


def _十六进制(v: dict) -> str:
    s = "|".join(
        [
            v["对号"],
            v["甲端"],
            v["乙端"],
            v["甲域"],
            v["乙域"],
            str(v["活"]),
            v["错码"],
        ]
    )
    return s.encode().hex()


def test_正例袋样张字节级对拍(连):
    样 = _载(正例袋)
    assert 样, "half_pair_ok 料袋不能空"
    前 = 半截.水位(连)
    for 张 in 样:
        r = 半截.成对(连, 张["甲域"], 张["乙域"], 密钥=张["密钥"])
        assert r["ok"] is True
        v = 半截.端(连, r["对号"])
        assert v["对号"] == 张["对号"]
        assert v["甲端"] == 张["甲端"] and v["乙端"] == 张["乙端"]
        assert v["活"] == 1
        assert _十六进制(
            {**v, "甲域": 张["甲域"], "乙域": 张["乙域"], "错码": ""}
        ) == 张["十六进制"]
    assert 半截.活对数(连) == len(样)
    assert 半截.半截对数(连) == 0
    assert 半截.水位(连)["对端口"] == 前["对端口"] + len(样)


def test_残端袋样张字节级对拍且不算活(连):
    样 = _载(残端袋)
    样 = [x for x in 样 if "对号" in x and "甲端" in x]
    assert 样, "half_pair_torn 料袋不能空"
    for 张 in 样:
        r = 半截.造残(
            连,
            张["甲域"],
            张["乙域"],
            密钥=张["密钥"],
            故障=张["故障"],
        )
        assert r["对号"] == 张["对号"]
        v = 半截.端(连, r["对号"])
        assert v["甲端"] == 张["甲端"] and v["乙端"] == 张["乙端"]
        assert v["活"] == 0
        assert _十六进制(
            {**v, "甲域": 张["甲域"], "乙域": 张["乙域"], "错码": 张["错码"]}
        ) == 张["十六进制"]
    assert 半截.活对数(连) == 0
    assert 半截.半截对数(连) == len(样)


def test_残端袋邻域票按对号分袋(连):
    样 = {x["密钥"]: x for x in _载(残端袋) if "密钥" in x and "对号" in x}
    本 = 样["半截|邻域票串|本证"]
    邻 = 样["半截|邻域票串|邻证"]
    assert 本["对号"] != 邻["对号"]
    半截.造残(连, "域甲", "域乙", 本["密钥"], 故障=本["故障"])
    半截.造残(连, "域甲", "域乙", 邻["密钥"], 故障=邻["故障"])
    assert 半截.附着数(连, 本["对号"]) == 1
    assert 半截.附着数(连, 邻["对号"]) == 1
    # 本证：乙落甲回 → 乙端有、甲端空；邻证：甲落乙回 → 甲端有、乙端空。
    assert 半截.端(连, 本["对号"])["甲端"] == ""
    assert 半截.端(连, 本["对号"])["乙端"] != ""
    assert 半截.端(连, 邻["对号"])["甲端"] != ""
    assert 半截.端(连, 邻["对号"])["乙端"] == ""


def test_预置域料袋可成对(连):
    域 = json.loads((料袋根 / "预置域.json").read_text(encoding="utf-8"))
    # 域甲域乙已预置；成对后两域附着各一票。
    assert 域[0]["域号"] == "域甲" and 域[1]["域号"] == "域乙"
    r = 半截.成对(连, 域[0]["域号"], 域[1]["域号"], 密钥="成对|预置袋|甲")
    assert r["ok"] is True
    袋 = {x["域号"]: x for x in 半截.域附着(连)}
    assert 袋["域甲"]["票数"] == 1 and 袋["域乙"]["票数"] == 1
