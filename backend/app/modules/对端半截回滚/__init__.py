"""对端半截回滚。

成对提交与两端落库同成败：一次事务里写 对端口 / 两域附着 / 成对票；甲端、
乙端、甲域附着、乙域附着只要缺一票，整票退回成对前水位，绝不留下“假活对”。

同票权威只留一条：活对判定只看对端口侧（视图() / 活对数()），网域袋附着只
作票证（域附着()），不另立第二套活对口径。总览 活对、桥纽核对端核、对端口
页活对徽、联通屏活对徽全部走 活对数() 同一计数源。

半截键与正常成对键拆开：正常对号用 对- 前缀，半截残对用 半对- 前缀，密钥
按 成对| / 半截| 分袋。造残 只收 半截| 密钥，避免残键串进本对。

半截故障语义（按“落=已落库、回=已回滚”）：
  甲落乙回 → 甲端有、乙端空
  乙落甲回 → 乙端有、甲端空
  甲端缺 / 乙端缺 → 对应一端缺
"""
from __future__ import annotations

import fcntl
import json
import time
import uuid
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

错码半截 = "对端半截"
错码相抢 = "同域成对相抢"
错码缺票 = "两域附着缺票"
错码非活 = "网域非活不可成对"

半截故障 = ("甲落乙回", "乙落甲回", "甲端缺", "乙端缺")


class 半截异常(Exception):
    pass


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 新号(前缀: str) -> str:
    return f"{前缀}-{uuid.uuid4().hex[:10]}"


def 对号由密钥(密钥: str) -> str:
    前缀 = "半对-" if 密钥.startswith("半截|") else "对-"
    return f"{前缀}{sha256(密钥.encode()).hexdigest()[:10]}"


def 端名(对号: str) -> tuple[str, str]:
    尾 = 对号.split("-")[-1]
    return f"veth-{尾}-a", f"veth-{尾}-b"


def 初始化(c) -> None:
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 对端附着 (
  附号 TEXT PRIMARY KEY,
  对号 TEXT NOT NULL,
  侧 TEXT NOT NULL,
  域号 TEXT NOT NULL,
  票 INTEGER NOT NULL DEFAULT 0,
  记时 TEXT NOT NULL,
  UNIQUE(对号,侧)
);
CREATE TABLE IF NOT EXISTS 成对票 (
  票号 TEXT PRIMARY KEY,
  对号 TEXT NOT NULL UNIQUE,
  密钥 TEXT NOT NULL,
  甲域 TEXT NOT NULL,
  乙域 TEXT NOT NULL,
  甲端 TEXT NOT NULL DEFAULT '',
  乙端 TEXT NOT NULL DEFAULT '',
  甲端票 INTEGER NOT NULL DEFAULT 0,
  乙端票 INTEGER NOT NULL DEFAULT 0,
  甲域票 INTEGER NOT NULL DEFAULT 0,
  乙域票 INTEGER NOT NULL DEFAULT 0,
  票权 TEXT NOT NULL DEFAULT '对端口',
  水位 TEXT NOT NULL DEFAULT '{}',
  态 TEXT NOT NULL DEFAULT '暂',
  错码 TEXT NOT NULL DEFAULT '',
  记时 TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS 成对票_密钥 ON 成对票(密钥, 态);
"""
    )
    补列(c)


def 补列(c) -> None:
    需补 = (
        ("错码", "TEXT NOT NULL DEFAULT ''"),
        ("票权", "TEXT NOT NULL DEFAULT '对端口'"),
    )
    现有 = {r[1] for r in c.execute("PRAGMA table_info(对端口)").fetchall()}
    for 名, 声明 in 需补:
        if 名 not in 现有:
            c.execute(f"ALTER TABLE 对端口 ADD COLUMN {名} {声明}")
    c.commit()


def _锁目录() -> Path:
    from app import db

    目录 = Path(db.库路径).parent / "锁"
    目录.mkdir(parents=True, exist_ok=True)
    return 目录


def _加锁(甲域: str, 乙域: str):
    """同域袋成对互斥。真双线程/真双进程都靠 flock 冲突，整袋只许一票。"""
    f = open(_锁目录() / f"成对-{甲域}-{乙域}.lock", "a+")
    try:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.close()
        return None
    return f


def _解锁(f) -> None:
    if f is None:
        return
    try:
        fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    finally:
        f.close()


def 水位(c) -> dict:
    return {
        "对端口": c.execute("SELECT COUNT(*) FROM 对端口").fetchone()[0],
        "成对票": c.execute("SELECT COUNT(*) FROM 成对票").fetchone()[0],
        "对端附着": c.execute("SELECT COUNT(*) FROM 对端附着").fetchone()[0],
    }


def _视行(r) -> dict:
    甲端 = (r["甲端"] or "").strip()
    乙端 = (r["乙端"] or "").strip()
    甲有无 = 1 if 甲端 else 0
    乙有无 = 1 if 乙端 else 0
    态 = r["态"]
    错码 = (r["错码"] if "错码" in r.keys() else "") or ""
    if not 甲有无 or not 乙有无:
        错码 = 错码半截
    活 = 1 if (态 == "活" and 甲有无 and 乙有无 and not 错码) else 0
    if 活:
        徽 = "活对"
    elif 错码 == 错码半截:
        徽 = "残端"
    else:
        徽 = "非活"
    return {
        "对号": r["对号"],
        "甲端": 甲端,
        "乙端": 乙端,
        "甲域": r["甲域"],
        "乙域": r["乙域"],
        "甲端有无": 甲有无,
        "乙端有无": 乙有无,
        "态": 态,
        "活": 活,
        "活对徽": 徽,
        "错码": 错码,
        "票权": (r["票权"] if "票权" in r.keys() else "对端口") or "对端口",
        "成对时": r["成对时"],
    }


def 视图(c) -> list[dict]:
    rows = c.execute("SELECT * FROM 对端口 ORDER BY 成对时, 对号").fetchall()
    return [_视行(r) for r in rows]


def 活对数(c) -> int:
    return sum(1 for x in 视图(c) if x["活"])


def 半截对数(c) -> int:
    return sum(1 for x in 视图(c) if x["错码"] == 错码半截)


def 端(c, 对号: str) -> dict | None:
    r = c.execute("SELECT * FROM 对端口 WHERE 对号=?", (对号,)).fetchone()
    if not r:
        return None
    v = _视行(r)
    return {
        "对号": v["对号"],
        "甲端": v["甲端"],
        "甲端有无": v["甲端有无"],
        "乙端": v["乙端"],
        "乙端有无": v["乙端有无"],
        "活": v["活"],
        "错码": v["错码"],
    }


def 点名(v: dict) -> str:
    """半截错配单独点名：甲亮乙空 / 乙亮甲空 / 两空。"""
    if v["活"] or v["错码"] != 错码半截:
        return ""
    if v["甲端有无"] and not v["乙端有无"]:
        return f"对{v['对号']}甲端亮乙端空"
    if v["乙端有无"] and not v["甲端有无"]:
        return f"对{v['对号']}乙端亮甲端空"
    return f"对{v['对号']}对端两空"


def 错配(c) -> list[dict]:
    return [{**v, "点名": 点名(v)} for v in 视图(c) if 点名(v)]


def 附着数(c, 对号: str) -> int:
    return c.execute("SELECT COUNT(*) FROM 对端附着 WHERE 对号=?", (对号,)).fetchone()[0]


def 域附着(c) -> list[dict]:
    """网域袋附着侧只给票证，不参与活对裁决。"""
    rows = c.execute(
        """SELECT 域号, COUNT(*) AS 端数, SUM(票) AS 票数
        FROM 对端附着 GROUP BY 域号 ORDER BY 域号"""
    ).fetchall()
    return [dict(r) for r in rows]


def 票(c, 对号: str) -> dict | None:
    r = c.execute("SELECT * FROM 成对票 WHERE 对号=?", (对号,)).fetchone()
    return dict(r) if r else None


def _写票(
    c, 对号, 密钥, 甲域, 乙域, 甲端, 乙端,
    甲端票, 乙端票, 甲域票, 乙域票, 水位前, 态="暂", 错码="",
):
    c.execute(
        """INSERT INTO 成对票(票号,对号,密钥,甲域,乙域,甲端,乙端,甲端票,乙端票,
        甲域票,乙域票,票权,水位,态,错码,记时)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            新号("票"), 对号, 密钥, 甲域, 乙域, 甲端, 乙端, 甲端票, 乙端票,
            甲域票, 乙域票, "对端口",
            json.dumps(水位前, ensure_ascii=False, sort_keys=True),
            态, 错码, 现在(),
        ),
    )


def _写附着(c, 对号, 侧, 域号, 票):
    c.execute(
        "INSERT INTO 对端附着(附号,对号,侧,域号,票,记时) VALUES(?,?,?,?,?,?)",
        (新号("附"), 对号, 侧, 域号, 票, 现在()),
    )


def _写对端口(c, 对号, 甲端, 乙端, 甲域, 乙域, 态, 错码=""):
    c.execute(
        """INSERT INTO 对端口(对号,甲端,乙端,甲域,乙域,态,成对时,错码,票权)
        VALUES(?,?,?,?,?,?,?,?,?)""",
        (对号, 甲端, 乙端, 甲域, 乙域, 态, 现在(), 错码, "对端口"),
    )


def _清行(c, 对号) -> None:
    c.execute("DELETE FROM 对端附着 WHERE 对号=?", (对号,))
    c.execute("DELETE FROM 成对票 WHERE 对号=?", (对号,))
    c.execute("DELETE FROM 对端口 WHERE 对号=?", (对号,))


def 成对(
    c,
    甲域: str = "域甲",
    乙域: str = "域乙",
    甲端: str = "",
    乙端: str = "",
    密钥: str | None = None,
    故障: str | None = None,
    持锁秒: float = 0.0,
) -> dict:
    """成对提交：两域附着 + 两端 + 成对票 同事务同成败。

    故障注入只让事务在写半截处中断，整票回滚；正常路径四票齐才落活对。
    失败返回 对号="" / 甲端="" / 乙端=""，空手退出，不留假活。
    """
    if 故障 and 故障 not in 半截故障:
        raise 半截异常(f"未知故障{故障}")
    if 密钥 and not 密钥.startswith("成对|"):
        raise 半截异常("成对密钥必须走 成对| 分袋")
    域甲 = c.execute("SELECT * FROM 网域袋 WHERE 域号=?", (甲域,)).fetchone()
    域乙 = c.execute("SELECT * FROM 网域袋 WHERE 域号=?", (乙域,)).fetchone()
    if not 域甲 or not 域乙:
        raise 半截异常(错码缺票)
    if 域甲["态"] != "活" or 域乙["态"] != "活":
        raise 半截异常(错码非活)

    密钥 = 密钥 or f"成对|{甲域}|{乙域}|{uuid.uuid4().hex}"
    对号 = 对号由密钥(密钥)
    锁 = _加锁(甲域, 乙域)
    if 锁 is None:
        空 = 水位(c)
        return {
            "ok": False,
            "错码": 错码相抢,
            "对号": "",
            "甲端": "",
            "乙端": "",
            "水位前": 空,
            "水位后": 空,
            "总览": _总览(c),
        }
    try:
        水位前 = 水位(c)
        原隔离 = c.isolation_level
        c.isolation_level = None
        try:
            c.execute("BEGIN IMMEDIATE")
            if 持锁秒 > 0:
                time.sleep(持锁秒)
            已 = c.execute(
                "SELECT * FROM 成对票 WHERE 密钥=? AND 态='活'", (密钥,)
            ).fetchone()
            if 已:
                c.execute("ROLLBACK")
                return {
                    "ok": True,
                    "幂等": True,
                    "对号": 已["对号"],
                    "甲端": 已["甲端"],
                    "乙端": 已["乙端"],
                    "密钥": 密钥,
                    "水位前": 水位前,
                    "水位后": 水位(c),
                    "总览": _总览(c),
                }
            # 同对号若有旧残票旧残端，先清掉再提交，避免半截键串进本对。
            _清行(c, 对号)
            # 故障注入：模拟“一端已落库、另一端回滚”的半截中途。
            # 甲落乙回 → 甲端有、乙端空；乙落甲回 → 乙端有、甲端空。
            缺甲 = 故障 in ("甲端缺", "乙落甲回")
            缺乙 = 故障 in ("乙端缺", "甲落乙回")
            a, b = 端名(对号)
            甲端 = "" if 缺甲 else (甲端 or a)
            乙端 = "" if 缺乙 else (乙端 or b)

            甲端票 = 1 if 甲端 else 0
            乙端票 = 1 if 乙端 else 0
            _写票(
                c, 对号, 密钥, 甲域, 乙域, 甲端, 乙端,
                甲端票, 乙端票, 1, 1, 水位前,
                态="暂", 错码="" if (甲端票 and 乙端票) else 错码半截,
            )
            if 甲端:
                _写附着(c, 对号, "甲", 甲域, 1)
            if 乙端:
                _写附着(c, 对号, "乙", 乙域, 1)

            # 半截中途或四票不齐：整票回滚，绝不留“假活对”。
            if 故障 in 半截故障 or not (甲端票 and 乙端票):
                raise 半截异常(错码半截)
            if 附着数(c, 对号) != 2:
                raise 半截异常(错码缺票)
            _写对端口(c, 对号, 甲端, 乙端, 甲域, 乙域, "活", "")
            c.execute("UPDATE 成对票 SET 态='活',错码='' WHERE 对号=?", (对号,))
            c.commit()
        except 半截异常 as e:
            c.rollback()
            return {
                "ok": False,
                "错码": str(e),
                "对号": "",
                "甲端": "",
                "乙端": "",
                "水位前": 水位前,
                "水位后": 水位(c),
                "总览": _总览(c),
            }
        except Exception:
            c.rollback()
            raise
        finally:
            c.isolation_level = 原隔离 or ""
    finally:
        _解锁(锁)

    return {
        "ok": True,
        "幂等": False,
        "对号": 对号,
        "甲端": 甲端,
        "乙端": 乙端,
        "密钥": 密钥,
        "水位前": 水位前,
        "水位后": 水位(c),
        "总览": _总览(c),
    }


def 造残(
    c,
    甲域: str = "域甲",
    乙域: str = "域乙",
    密钥: str = "",
    甲端: str = "",
    乙端: str = "",
    伪活: bool = False,
    故障: str = "甲落乙回",
) -> dict:
    """造半截残端（旧半提交留下的料）：只落一侧端与票，活对数永不认它。

    伪活=True 模拟旧代码把残端错写成 态='活'，拉起收口必须降级。
    """
    密钥 = 密钥 or f"半截|{甲域}|{乙域}|{uuid.uuid4().hex}"
    if not 密钥.startswith("半截|"):
        raise 半截异常("残端密钥必须走 半截| 分袋")
    对号 = 对号由密钥(密钥)
    a, b = 端名(对号)
    if 故障 not in ("甲落乙回", "乙落甲回", "甲端缺", "乙端缺"):
        raise 半截异常(f"未知残端{故障}")
    if 故障 == "乙落甲回" or 故障 == "甲端缺":
        甲端 = 甲端 or ""
        乙端 = 乙端 or b
    else:
        甲端 = 甲端 or a
        乙端 = 乙端 or ""
    态 = "活" if 伪活 else "半截"
    水位前 = 水位(c)
    原隔离 = c.isolation_level
    c.isolation_level = None
    try:
        c.execute("BEGIN IMMEDIATE")
        _清行(c, 对号)
        _写票(
            c, 对号, 密钥, 甲域, 乙域, 甲端, 乙端,
            1 if 甲端 else 0, 1 if 乙端 else 0, 1, 1, 水位前,
            态="半", 错码=错码半截,
        )
        if 甲端:
            _写附着(c, 对号, "甲", 甲域, 1)
        if 乙端:
            _写附着(c, 对号, "乙", 乙域, 1)
        _写对端口(c, 对号, 甲端, 乙端, 甲域, 乙域, 态, 错码半截)
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.isolation_level = 原隔离 or ""
    return {
        "对号": 对号,
        "甲端": 甲端,
        "乙端": 乙端,
        "密钥": 密钥,
        "态": 态,
        "错码": 错码半截,
    }


def 收口(c) -> dict:
    """拉起收口：把伪活的半截行降为半截，活对数不再计。"""
    rows = c.execute("SELECT * FROM 对端口 WHERE 态='活'").fetchall()
    降 = [
        r["对号"]
        for r in rows
        if not (r["甲端"] or "").strip() or not (r["乙端"] or "").strip()
    ]
    if 降:
        占位 = ",".join("?" * len(降))
        c.execute(
            f"UPDATE 对端口 SET 态='半截',错码=? WHERE 对号 IN ({占位})",
            [错码半截, *降],
        )
        c.execute(
            f"UPDATE 成对票 SET 态='半',错码=? WHERE 对号 IN ({占位})",
            [错码半截, *降],
        )
        c.commit()
    return {"降级数": len(降), "降号": 降}


def 清残(c) -> dict:
    """单独可绿：抹掉半截残端与残票，退回成对前水位。"""
    水位前 = 水位(c)
    残号 = [
        r["对号"]
        for r in c.execute("SELECT * FROM 对端口").fetchall()
        if r["态"] != "活"
        or (r["错码"] or "") == 错码半截
        or not (r["甲端"] or "").strip()
        or not (r["乙端"] or "").strip()
    ]
    if not 残号:
        return {"清除数": 0, "残号": [], "水位前": 水位前, "水位后": 水位(c)}
    占位 = ",".join("?" * len(残号))
    c.execute(f"DELETE FROM 对端附着 WHERE 对号 IN ({占位})", 残号)
    c.execute(f"DELETE FROM 成对票 WHERE 对号 IN ({占位})", 残号)
    c.execute(f"DELETE FROM 对端口 WHERE 对号 IN ({占位})", 残号)
    c.commit()
    return {
        "清除数": len(残号),
        "残号": 残号,
        "水位前": 水位前,
        "水位后": 水位(c),
    }


def 抽证(c, 对号: str) -> dict:
    """抽掉半截证：只删成对票，留下对端口/附着，用来切开验两端名。"""
    n = c.execute("DELETE FROM 成对票 WHERE 对号=?", (对号,)).rowcount
    c.commit()
    return {"对号": 对号, "抽出数": n, "水位后": 水位(c)}


def 旁听(c) -> list[dict]:
    """拆缆账旁听：账行对应的口若落在半截对，就地单独点名。"""
    out = []
    for 账 in c.execute("SELECT * FROM 拆缆账 ORDER BY 记时").fetchall():
        缆 = c.execute("SELECT * FROM 挂缆单 WHERE 缆号=?", (账["缆号"],)).fetchone()
        out.append(_旁听行(c, 账, 缆))
    return out


def _旁听行(c, 账, 缆) -> dict:
    if 缆:
        对 = c.execute(
            "SELECT * FROM 对端口 WHERE 甲端=? OR 乙端=? ORDER BY 成对时 DESC LIMIT 1",
            (缆["口名"], 缆["口名"]),
        ).fetchone()
    else:
        对 = None
    if 对:
        v = _视行(对)
        return {
            "账号": 账["账号"],
            "缆号": 账["缆号"],
            "口名": 缆["口名"],
            "对号": v["对号"],
            "甲端": v["甲端"],
            "甲端有无": v["甲端有无"],
            "乙端": v["乙端"],
            "乙端有无": v["乙端有无"],
            "活": v["活"],
            "错码": v["错码"],
            "点名": 点名(v),
        }
    return {
        "账号": 账["账号"],
        "缆号": 账["缆号"],
        "口名": 缆["口名"] if 缆 else "",
        "对号": "",
        "甲端": "",
        "甲端有无": 0,
        "乙端": "",
        "乙端有无": 0,
        "活": 0,
        "错码": "",
        "点名": "",
    }


def _总览(c) -> dict:
    from app.modules import 桥纽栈

    return 桥纽栈.总览(c)
