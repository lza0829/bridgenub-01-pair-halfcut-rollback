import pytest

from app.modules import 对端半截回滚 as 半截


@pytest.fixture()
def 连(client):
    from app.db import 连接

    c = 连接()
    try:
        yield c
    finally:
        c.close()


def 造残端(c, 故障="甲落乙回", 密钥=None):
    return 半截.造残(c, "域甲", "域乙", 密钥 or f"半截|{故障}|夹具", 故障=故障)


def test_甲落乙回残端不算活对(连):
    r = 造残端(连, "甲落乙回", "半截|甲落乙回|域甲|域乙")
    v = 半截.端(连, r["对号"])
    assert v["甲端有无"] == 1 and v["乙端有无"] == 0
    assert v["活"] == 0
    assert 半截.活对数(连) == 0
    assert 半截.半截对数(连) == 1
    assert 半截.点名(v) == f"对{r['对号']}甲端亮乙端空"


def test_乙落甲回残端不算活对(连):
    r = 造残端(连, "乙落甲回", "半截|乙落甲回|域甲|域乙")
    v = 半截.端(连, r["对号"])
    assert v["甲端有无"] == 0 and v["乙端有无"] == 1
    assert v["活"] == 0
    assert 半截.点名(v) == f"对{r['对号']}乙端亮甲端空"


def test_伪活残端收口后不算活对(连):
    半截.造残(连, "域甲", "域乙", "半截|伪活|域甲|域乙", 故障="甲落乙回", 伪活=True)
    assert 半截.活对数(连) == 0  # 视图口径直接拦住伪活，不靠收口兜
    r = 半截.收口(连)
    assert r["降级数"] == 1
    assert 半截.活对数(连) == 0


def test_成对中途半截整票退回(连):
    """甲端落库、乙端回滚：整票退回成对前水位，对端口/票/附着都不留。"""
    前 = 半截.水位(连)
    r = 半截.成对(连, "域甲", "域乙", 密钥="成对|半截中途", 故障="甲落乙回")
    assert r["ok"] is False
    assert r["错码"] == 半截.错码半截
    assert r["对号"] == "" and r["甲端"] == "" and r["乙端"] == ""
    assert r["水位后"] == r["水位前"] == 前
    assert 半截.活对数(连) == 0
    assert 连.execute("SELECT COUNT(*) FROM 成对票").fetchone()[0] == 前["成对票"]


def test_乙落甲回中途同票退回(连):
    前 = 半截.水位(连)
    r = 半截.成对(连, "域甲", "域乙", 密钥="成对|乙落中途", 故障="乙落甲回")
    assert r["ok"] is False and r["错码"] == 半截.错码半截
    assert r["水位后"] == 前


def test_抽证后半截端名切开验(连):
    r = 造残端(连, "甲落乙回", "半截|抽证|域甲|域乙")
    半截.抽证(连, r["对号"])
    v = 半截.端(连, r["对号"])  # 证抽掉，对端口两端名还能读
    assert v is not None
    assert v["甲端"] != "" and v["乙端"] == ""
    assert 半截.票(连, r["对号"]) is None


def test_邻域票不串进本对(连):
    本 = 半截.造残(
        连, "域甲", "域乙", 密钥="半截|邻域票串|本证", 故障="乙落甲回"
    )
    邻 = 半截.造残(
        连, "域甲", "域乙", 密钥="半截|邻域票串|邻证", 故障="甲落乙回"
    )
    assert 本["对号"] != 邻["对号"]
    v = 半截.端(连, 本["对号"])
    assert v["甲端有无"] == 0 and v["乙端有无"] == 1
    assert 半截.附着数(连, 本["对号"]) == 1
    assert 半截.附着数(连, 邻["对号"]) == 1


def test_两种错配在桥纽核单独点名(连):
    from app.modules import 桥纽栈

    a = 半截.造残(连, "域甲", "域乙", "半截|核甲亮|域甲|域乙", 故障="甲落乙回")
    b = 半截.造残(连, "域甲", "域乙", "半截|核乙亮|域甲|域乙", 故障="乙落甲回")
    核 = 桥纽栈.桥纽核(连)
    点名 = {x["对号"]: x["点名"] for x in 核["对端核"]}
    assert 点名[a["对号"]] == f"对{a['对号']}甲端亮乙端空"
    assert 点名[b["对号"]] == f"对{b['对号']}乙端亮甲端空"
    assert f"对{a['对号']}甲端亮乙端空" in 核["问题"]
    assert f"对{b['对号']}乙端亮甲端空" in 核["问题"]
    甲 = [x for x in 核["对端核"] if x["对号"] == a["对号"]][0]
    assert 甲["甲端有无"] == 1 and 甲["乙端有无"] == 0 and 甲["活"] == 0


def test_乙亮甲空在拆缆账旁听点名(连):
    r = 半截.造残(连, "域甲", "域乙", "半截|旁听乙亮|域甲|域乙", 故障="乙落甲回")
    ts = "2026-12-01T00:00:00Z"
    连.execute(
        "INSERT INTO 桥盘台(桥号,名,所属域,态,建时) VALUES(?,?,?,?,?)",
        ("桥-l2", "旧桥", "域乙", "开", ts),
    )
    连.execute(
        "INSERT INTO 挂缆单(缆号,口名,桥号,域号,态,挂时) VALUES(?,?,?,?,?,?)",
        ("缆-l2", r["乙端"], "桥-l2", "域乙", "忙", ts),
    )
    连.execute(
        "INSERT INTO 拆缆账(账号,缆号,仍忙因,错码,记时) VALUES(?,?,?,?,?)",
        ("拆-l2", "缆-l2", "口仍忙点", "忙点拆缆拒", ts),
    )
    连.commit()
    旁 = 半截.旁听(连)
    assert len(旁) == 1
    assert 旁[0]["点名"] == f"对{r['对号']}乙端亮甲端空"
    assert 旁[0]["活"] == 0


def test_半截窗口内联通屏不画残端为活对(client):
    """对端成对注入半截中断后，活对计数与徽都不涨；残端计入半截对。"""
    前 = client.get("/总览").json()
    for 故障 in ("甲落乙回", "乙落甲回"):
        r = client.post(
            "/对端成对", json={"故障": 故障, "密钥": f"成对|{故障}|窗口屏"}
        ).json()
        assert r["ok"] is False and r["水位后"] == r["水位前"]
    后 = client.get("/总览").json()
    assert 后["活对"] == 前["活对"]
    assert 后["半截对"] == 前["半截对"]
    rows = client.get("/对端口").json()
    assert all(x["活对徽"] != "活对" or x["活"] == 1 for x in rows)
    核 = client.get("/桥纽核").json()
    assert 核["活对数"] == 后["活对"]  # 同一计数源

    # 再造可观察残端，屏上只许「残端」徽，活对不增。
    client.post(
        "/造半截残端", json={"故障": "甲落乙回", "密钥": "半截|屏残|域甲|域乙"}
    )
    屏 = client.get("/总览").json()
    assert 屏["活对"] == 后["活对"]
    assert 屏["半截对"] == 后["半截对"] + 1
    残留 = [x for x in client.get("/对端口").json() if x["错码"] == "对端半截"]
    assert 残留 and all(x["活对徽"] == "残端" and x["活"] == 0 for x in 残留)


def test_拆缆账旁听点名残端(连):
    半截.造残(连, "域甲", "域乙", "半截|甲落乙回|域甲|域乙")
    半截.造残(连, "域甲", "域乙", "半截|旁听邻|域甲|域乙")
    # 把残端缆和账直接落库（复刻旧半截留下的账）。
    残 = 半截.视图(连)
    甲对 = [v for v in 残 if v["甲端有无"] and not v["乙端有无"]][0]
    ts = "2026-12-01T00:00:00Z"
    连.execute(
        "INSERT INTO 桥盘台(桥号,名,所属域,态,建时) VALUES(?,?,?,?,?)",
        ("桥-legacy", "旧桥", "域甲", "开", ts),
    )
    连.execute(
        "INSERT INTO 挂缆单(缆号,口名,桥号,域号,态,挂时) VALUES(?,?,?,?,?,?)",
        ("缆-legacy", 甲对["甲端"], "桥-legacy", "域甲", "忙", ts),
    )
    连.execute(
        "INSERT INTO 拆缆账(账号,缆号,仍忙因,错码,记时) VALUES(?,?,?,?,?)",
        ("拆-legacy", "缆-legacy", "口仍忙点", "忙点拆缆拒", ts),
    )
    连.commit()
    旁 = 半截.旁听(连)
    assert len(旁) == 1
    assert 旁[0]["点名"] == f"对{甲对['对号']}甲端亮乙端空"
    assert 旁[0]["活"] == 0


def test_清残退回成对前水位(连):
    半截.成对(连, "域甲", "域乙", 密钥="成对|清残前")
    前 = 半截.水位(连)
    assert 半截.活对数(连) == 1
    半截.造残(连, "域甲", "域乙", "半截|清残|域甲|域乙")
    assert 半截.水位(连)["对端口"] > 前["对端口"]
    r = 半截.清残(连)
    assert r["清除数"] == 1
    assert r["水位后"] == 前  # 退回造残前水位，活对一票不动
    assert 半截.活对数(连) == 1
    assert 半截.半截对数(连) == 0


def test_清残空库也稳(连):
    r = 半截.清残(连)
    assert r["清除数"] == 0
    assert r["水位后"] == r["水位前"]


def test_半截与正常成对交错(连):
    半截.造残(连, "域甲", "域乙", "半截|交错残|域甲|域乙", 故障="甲落乙回")
    ok = 半截.成对(连, "域甲", "域乙", 密钥="成对|交错后|甲")
    assert ok["ok"] is True
    assert 半截.活对数(连) == 1
    assert 半截.半截对数(连) == 1
    assert 半截.端(连, ok["对号"])["活"] == 1


def test_域甲域乙预置可成对(连):
    r = 半截.成对(连, "域乙", "域甲", 密钥="成对|交错|域乙|域甲")
    assert r["ok"] is True
    assert 半截.端(连, r["对号"])["活"] == 1


def test_同域双线程抢成对只能失败闭(库):
    """真双线程对撞：一胜一败，败方空手；不是连点幂等。"""
    import threading

    from app.db import 连接

    results = []

    def 跑():
        c = 连接()
        try:
            results.append(
                半截.成对(c, "域甲", "域乙", 密钥="成对|对撞|真线程", 持锁秒=0.6)
            )
        finally:
            c.close()

    ts = [threading.Thread(target=跑) for _ in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert len(results) == 2
    胜 = [r for r in results if r["ok"]]
    败 = [r for r in results if not r["ok"]]
    assert len(胜) == 1 and len(败) == 1
    assert 败[0]["错码"] == 半截.错码相抢
    assert 败[0]["对号"] == "" and 败[0]["甲端"] == "" and 败[0]["乙端"] == ""
    c = 连接()
    try:
        assert 半截.活对数(c) == 1
    finally:
        c.close()


def test_幂等键连点两次不冒充双线程(连):
    a = 半截.成对(连, "域甲", "域乙", 密钥="成对|幂等连点")
    b = 半截.成对(连, "域甲", "域乙", 密钥="成对|幂等连点")
    assert a["ok"] is True and a["幂等"] is False
    assert b["ok"] is True and b["幂等"] is True
    assert b["对号"] == a["对号"]
    assert 半截.活对数(连) == 1


def test_半截键与正常成对键前缀分开(连):
    r = 半截.造残(连, "域甲", "域乙", "半截|分袋|域甲|域乙")
    assert r["对号"].startswith("半对-")
    ok = 半截.成对(连, "域甲", "域乙", 密钥="成对|分袋|域甲|域乙")
    assert ok["对号"].startswith("对-")
    assert ok["对号"] != r["对号"]
