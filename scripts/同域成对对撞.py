"""同域成对对撞：真双线程同域袋抢成对，只许一胜一败。

用法（在 isolated 临时库上跑，不碰正式库）::

    python scripts/同域成对对撞.py
    python scripts/同域成对对撞.py --数据目录 /tmp/桥纽对撞

退出码 0：恰一胜一败，败方空手，活对恰 1；
退出码 1：出现双胜 / 双活对 / 败方带残端。
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import threading
from pathlib import Path

后端根 = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(后端根))

import app.db as dbmod  # noqa: E402
from app import seed  # noqa: E402
from app.db import 连接  # noqa: E402
from app.modules import 对端半截回滚 as 半截  # noqa: E402


def 跑一次(目录: Path) -> dict:
    dbmod.数据目录 = 目录
    dbmod.库路径 = 目录 / "桥纽.db"
    seed.初始化库()

    结果: list[dict] = []
    起跑 = threading.Barrier(2)

    def 抢():
        c = 连接()
        try:
            起跑.wait()
            结果.append(
                半截.成对(
                    c, "域甲", "域乙", 密钥="成对|对撞|真双线程", 持锁秒=0.6
                )
            )
        finally:
            c.close()

    线程 = [threading.Thread(target=抢) for _ in range(2)]
    for t in 线程:
        t.start()
    for t in 线程:
        t.join()

    c = 连接()
    try:
        活数 = 半截.活对数(c)
        对数 = c.execute("SELECT COUNT(*) FROM 对端口").fetchone()[0]
    finally:
        c.close()

    胜 = [r for r in 结果 if r["ok"]]
    败 = [r for r in 结果 if not r["ok"]]
    败方空手 = all(not r["对号"] and not r["甲端"] and not r["乙端"] for r in 败)

    def 有相抢(r):
        return r.get("错码") == 半截.错码相抢

    # 真双线程抢：恰一胜一败，败方相抢且空手；绝不许双活对 / 双对端口行。
    通过 = (
        len(结果) == 2
        and len(胜) == 1
        and len(败) == 1
        and 有相抢(败[0])
        and 败方空手
        and 活数 == 1
        and 对数 == 1
    )
    return {
        "通过": 通过,
        "活对": 活数,
        "对端口行": 对数,
        "胜": 胜,
        "败": 败,
        "败方空手": 败方空手,
        "同域相抢": sum(1 for r in 败 if 有相抢(r)),
    }


def 主() -> int:
    ap = argparse.ArgumentParser(description="同域成对对撞（真双线程）")
    ap.add_argument("--数据目录", default="")
    ap.add_argument("--保留", action="store_true", help="保留临时库以便回看")
    a = ap.parse_args()
    临时 = None
    if a.数据目录:
        目录 = Path(a.数据目录)
    else:
        临时 = tempfile.TemporaryDirectory(prefix="桥纽对撞-")
        目录 = Path(临时.name)
    目录.mkdir(parents=True, exist_ok=True)
    try:
        r = 跑一次(目录)
    finally:
        if 临时 and not a.保留:
            临时.cleanup()
    print(json.dumps(r, ensure_ascii=False, indent=2, default=str))
    return 0 if r["通过"] else 1


if __name__ == "__main__":
    raise SystemExit(主())
