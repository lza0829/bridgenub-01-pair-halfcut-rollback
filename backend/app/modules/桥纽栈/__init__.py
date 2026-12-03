"""虚接口 / 桥接挂口主链。"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from app.modules import 对端半截回滚 as 半截


class 桥纽异常(Exception):
    pass


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 新号(前缀: str) -> str:
    return f"{前缀}-{uuid.uuid4().hex[:10]}"


def 初始化(c) -> None:
    c.executescript(
        """
CREATE TABLE IF NOT EXISTS 网域袋 (
  域号 TEXT PRIMARY KEY,
  名 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '活',
  入册时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 对端口 (
  对号 TEXT PRIMARY KEY,
  甲端 TEXT NOT NULL,
  乙端 TEXT NOT NULL,
  甲域 TEXT NOT NULL,
  乙域 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '活',
  成对时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 桥盘台 (
  桥号 TEXT PRIMARY KEY,
  名 TEXT NOT NULL,
  所属域 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '开',
  建时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 挂缆单 (
  缆号 TEXT PRIMARY KEY,
  口名 TEXT NOT NULL,
  桥号 TEXT NOT NULL,
  域号 TEXT NOT NULL,
  态 TEXT NOT NULL DEFAULT '挂',
  挂时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 通断试 (
  试号 TEXT PRIMARY KEY,
  源口 TEXT NOT NULL,
  目标口 TEXT NOT NULL,
  结果 TEXT NOT NULL,
  记时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 拆缆账 (
  账号 TEXT PRIMARY KEY,
  缆号 TEXT NOT NULL,
  仍忙因 TEXT NOT NULL DEFAULT '',
  错码 TEXT NOT NULL,
  记时 TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS 空桩 (
  名 TEXT PRIMARY KEY,
  说明 TEXT NOT NULL DEFAULT '',
  态 TEXT NOT NULL DEFAULT '空'
);
"""
    )
    半截.初始化(c)


def 演示清台(c) -> dict:
    初始化(c)
    for t in ("拆缆账", "通断试", "挂缆单", "桥盘台", "对端附着", "成对票", "对端口", "网域袋"):
        c.execute(f"DELETE FROM {t}")
    ts = 现在()
    c.execute(
        "INSERT INTO 网域袋(域号,名,态,入册时) VALUES(?,?,?,?)",
        ("域甲", "业务域甲", "活", ts),
    )
    c.execute(
        "INSERT INTO 网域袋(域号,名,态,入册时) VALUES(?,?,?,?)",
        ("域乙", "旁路域乙", "活", ts),
    )
    c.commit()
    return 总览(c)


def 总览(c) -> dict:
    # 活对只认对端口侧一条权威口径，半截残端永不加减进活对。
    return {
        "域数": c.execute("SELECT COUNT(*) FROM 网域袋").fetchone()[0],
        "对数": c.execute("SELECT COUNT(*) FROM 对端口").fetchone()[0],
        "活对": 半截.活对数(c),
        "半截对": 半截.半截对数(c),
        "桥数": c.execute("SELECT COUNT(*) FROM 桥盘台").fetchone()[0],
        "挂缆数": c.execute("SELECT COUNT(*) FROM 挂缆单 WHERE 态!='卸'").fetchone()[0],
        "忙缆": c.execute("SELECT COUNT(*) FROM 挂缆单 WHERE 态='忙'").fetchone()[0],
        "试次": c.execute("SELECT COUNT(*) FROM 通断试").fetchone()[0],
        "拆账行": c.execute("SELECT COUNT(*) FROM 拆缆账").fetchone()[0],
    }


def 演示成对(c) -> dict:
    """演示成对走幂等键：连点两次第二次回幂等，不冒充同域相抢。"""
    try:
        r = 半截.成对(c, "域甲", "域乙", 密钥="成对|演示|域甲|域乙")
    except 半截.半截异常 as e:
        raise 桥纽异常(str(e)) from e
    if not r["ok"]:
        raise 桥纽异常(r["错码"])
    return {"对号": r["对号"], "甲端": r["甲端"], "乙端": r["乙端"], "总览": 总览(c)}


def 对端成对(
    c,
    甲域: str = "域甲",
    乙域: str = "域乙",
    甲端: str = "",
    乙端: str = "",
    密钥: str = "",
    故障: str = "",
    持锁秒: float = 0.0,
) -> dict:
    try:
        r = 半截.成对(
            c, 甲域, 乙域, 甲端, 乙端, 密钥 or None, 故障 or None, 持锁秒
        )
    except 半截.半截异常 as e:
        raise 桥纽异常(str(e)) from e
    r["总览"] = 总览(c)
    return r


def 演示建桥(c, 域号: str = "域甲") -> dict:
    域 = c.execute("SELECT * FROM 网域袋 WHERE 域号=?", (域号,)).fetchone()
    if not 域:
        raise 桥纽异常("网域不存在")
    if 域["态"] != "活":
        raise 桥纽异常("冻域不可建桥")
    ts = 现在()
    桥号 = 新号("桥")
    c.execute(
        "INSERT INTO 桥盘台(桥号,名,所属域,态,建时) VALUES(?,?,?,?,?)",
        (桥号, f"桥-{域号}", 域号, "开", ts),
    )
    c.commit()
    return {"桥号": 桥号, "总览": 总览(c)}


def _活对(c, 甲域: str = "", 乙域: str = ""):
    """活对判定只走 半截.视图()，残端不参与挂缆/试通选口。"""
    活 = [v for v in 半截.视图(c) if v["活"]]
    if 甲域:
        活 = [v for v in 活 if v["甲域"] == 甲域 or v["乙域"] == 甲域]
    if 乙域:
        活 = [v for v in 活 if v["乙域"] == 乙域 or v["甲域"] == 乙域]
    return 活


def 挂缆入桥(c, 桥号: str = "", 口名: str = "") -> dict:
    if not 桥号:
        桥 = c.execute("SELECT * FROM 桥盘台 WHERE 态='开' ORDER BY 建时 DESC LIMIT 1").fetchone()
    else:
        桥 = c.execute("SELECT * FROM 桥盘台 WHERE 桥号=?", (桥号,)).fetchone()
    if not 桥:
        raise 桥纽异常("无可用桥盘")
    if 桥["态"] != "开":
        raise 桥纽异常("封印桥不可挂缆")
    if not 口名:
        候 = _活对(c, 桥["所属域"])
        if not 候:
            raise 桥纽异常("无对端可挂")
        对 = sorted(候, key=lambda v: v["成对时"])[-1]
        口名 = 对["甲端"]
        域号 = 对["甲域"]
    else:
        对 = next(
            (v for v in 半截.视图(c) if v["活"] and 口名 in (v["甲端"], v["乙端"])),
            None,
        )
        if not 对:
            raise 桥纽异常("口名不在活对端上")
        域号 = 对["甲域"] if 口名 == 对["甲端"] else 对["乙域"]
        if 域号 != 桥["所属域"]:
            raise 桥纽异常("跨域串挂禁")
    已 = c.execute(
        "SELECT * FROM 挂缆单 WHERE 口名=? AND 态!='卸'",
        (口名,),
    ).fetchone()
    if 已:
        raise 桥纽异常("口已挂缆")
    ts = 现在()
    缆号 = 新号("缆")
    c.execute(
        "INSERT INTO 挂缆单(缆号,口名,桥号,域号,态,挂时) VALUES(?,?,?,?,?,?)",
        (缆号, 口名, 桥["桥号"], 域号, "挂", ts),
    )
    c.commit()
    return {"缆号": 缆号, "口名": 口名, "桥号": 桥["桥号"], "总览": 总览(c)}


def 占忙点(c, 缆号: str = "") -> dict:
    if not 缆号:
        缆 = c.execute(
            "SELECT * FROM 挂缆单 WHERE 态='挂' ORDER BY 挂时 DESC LIMIT 1"
        ).fetchone()
    else:
        缆 = c.execute("SELECT * FROM 挂缆单 WHERE 缆号=?", (缆号,)).fetchone()
    if not 缆:
        raise 桥纽异常("无挂态缆")
    if 缆["态"] == "卸":
        raise 桥纽异常("已卸不可占忙")
    c.execute("UPDATE 挂缆单 SET 态='忙' WHERE 缆号=?", (缆["缆号"],))
    c.commit()
    return {"缆号": 缆["缆号"], "态": "忙", "总览": 总览(c)}


def 强拆挂缆(c, 缆号: str) -> dict:
    缆 = c.execute("SELECT * FROM 挂缆单 WHERE 缆号=?", (缆号,)).fetchone()
    if not 缆:
        raise 桥纽异常("缆不存在")
    if 缆["态"] == "卸":
        raise 桥纽异常("已卸")
    if 缆["态"] == "忙":
        账号 = 新号("拆")
        c.execute(
            "INSERT INTO 拆缆账(账号,缆号,仍忙因,错码,记时) VALUES(?,?,?,?,?)",
            (账号, 缆号, "口仍忙点", "忙点拆缆拒", 现在()),
        )
        c.commit()
        return {"ok": False, "账号": 账号, "错码": "忙点拆缆拒", "总览": 总览(c)}
    c.execute("UPDATE 挂缆单 SET 态='卸' WHERE 缆号=?", (缆号,))
    c.commit()
    return {"ok": True, "缆号": 缆号, "总览": 总览(c)}


def 通断一试(c, 源口: str = "", 目标口: str = "") -> dict:
    if not 源口 or not 目标口:
        活 = _活对(c)
        if not 活:
            raise 桥纽异常("无活对端")
        对 = sorted(活, key=lambda v: v["成对时"])[-1]
        源口, 目标口 = 对["甲端"], 对["乙端"]
    源挂 = c.execute(
        "SELECT * FROM 挂缆单 WHERE 口名=? AND 态!='卸'", (源口,)
    ).fetchone()
    结果 = "通" if 源挂 else "断"
    试号 = 新号("试")
    c.execute(
        "INSERT INTO 通断试(试号,源口,目标口,结果,记时) VALUES(?,?,?,?,?)",
        (试号, 源口, 目标口, 结果, 现在()),
    )
    c.commit()
    return {"试号": 试号, "结果": 结果, "总览": 总览(c)}


def 桥纽核(c) -> dict:
    问题 = []
    对端核 = []
    活数 = 0
    for 对 in 半截.视图(c):
        点名 = 半截.点名(对)
        对端核.append(
            {
                "对号": 对["对号"],
                "甲端": 对["甲端"],
                "甲端有无": 对["甲端有无"],
                "乙端": 对["乙端"],
                "乙端有无": 对["乙端有无"],
                "甲域": 对["甲域"],
                "乙域": 对["乙域"],
                "活": 对["活"],
                "错码": 对["错码"],
                "点名": 点名,
            }
        )
        if 对["活"]:
            活数 += 1
        if 点名:
            问题.append(点名)
        for 域 in (对["甲域"], 对["乙域"]):
            if not c.execute("SELECT 1 FROM 网域袋 WHERE 域号=?", (域,)).fetchone():
                问题.append(f"对{对['对号']}缺域{域}")
        # 两端与两域附着同票齐；票权只认对端口侧，附着不对票即报。
        if 对["活"]:
            附着 = 半截.附着数(c, 对["对号"])
            if 附着 != 2:
                问题.append(f"对{对['对号']}附着{附着}票不足")
            票 = c.execute(
                "SELECT * FROM 成对票 WHERE 对号=?", (对["对号"],)
            ).fetchone()
            if not 票:
                问题.append(f"对{对['对号']}缺成对票")
            elif 票["票权"] != "对端口":
                问题.append(f"对{对['对号']}票权分歧")
    for 缆 in c.execute("SELECT * FROM 挂缆单 WHERE 态!='卸'").fetchall():
        桥 = c.execute("SELECT * FROM 桥盘台 WHERE 桥号=?", (缆["桥号"],)).fetchone()
        if not 桥:
            问题.append(f"缆{缆['缆号']}缺桥")
        elif 桥["所属域"] != 缆["域号"]:
            问题.append(f"缆{缆['缆号']}域桥不一致")
        对 = next(
            (
                v
                for v in 半截.视图(c)
                if v["活"] and 缆["口名"] in (v["甲端"], v["乙端"])
            ),
            None,
        )
        if not 对:
            问题.append(f"缆{缆['缆号']}口不在活对")
    return {
        "核对位": "通过" if not 问题 else "漂移",
        "问题": 问题,
        "活对数": 活数,
        "对端核": 对端核,
        "总览": 总览(c),
    }
