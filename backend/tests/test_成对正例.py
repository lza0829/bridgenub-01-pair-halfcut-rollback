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


def test_正例四票齐落活对(连):
    r = 半截.成对(连, "域甲", "域乙", 密钥="成对|正例|甲")
    assert r["ok"] is True
    assert r["幂等"] is False
    assert r["甲端"] and r["乙端"]
    票 = 半截.票(连, r["对号"])
    assert 票["甲端票"] == 1 and 票["乙端票"] == 1
    assert 票["甲域票"] == 1 and 票["乙域票"] == 1
    assert 票["票权"] == "对端口"
    assert 半截.附着数(连, r["对号"]) == 2
    assert 半截.端(连, r["对号"])["活"] == 1
    assert 半截.活对数(连) == 1


def test_正例两域附着票与端同齐(连):
    r = 半截.成对(连, "域甲", "域乙", 密钥="成对|正例|乙")
    域附 = {x["域号"]: x for x in 半截.域附着(连)}
    assert 域附["域甲"]["票数"] == 1
    assert 域附["域乙"]["票数"] == 1
    assert 域附["域甲"]["端数"] == 1
    assert 域附["域乙"]["端数"] == 1
    v = 半截.端(连, r["对号"])
    assert v["甲端有无"] == 1 and v["乙端有无"] == 1


def test_正例币位与库行数同票(连):
    r = 半截.成对(连, "域甲", "域乙", 密钥="成对|正例|水位")
    assert r["水位前"]["对端口"] + 1 == r["水位后"]["对端口"]
    assert r["水位前"]["成对票"] + 1 == r["水位后"]["成对票"]
    assert r["水位前"]["对端附着"] + 2 == r["水位后"]["对端附着"]


def test_正例总览活对同源(连):
    from app.modules import 桥纽栈

    半截.成对(连, "域甲", "域乙", 密钥="成对|正例|总览")
    半截.成对(连, "域乙", "域甲", 密钥="成对|正例|反序")
    概 = 桥纽栈.总览(连)
    assert 概["活对"] == 半截.活对数(连) == 2
    assert 概["半截对"] == 0
    核 = 桥纽栈.桥纽核(连)
    assert 核["活对数"] == 概["活对"]
    assert 核["核对位"] == "通过"
    assert all(x["活对徽"] == "活对" for x in 半截.视图(连))


def test_正例跨域反序成对(连):
    r = 半截.成对(连, "域乙", "域甲", 密钥="成对|正例|反序甲")
    assert r["ok"] is True
    v = [x for x in 半截.视图(连) if x["对号"] == r["对号"]][0]
    assert v["甲域"] == "域乙" and v["乙域"] == "域甲"
    assert v["活"] == 1


def test_正例幂等重试仍单票(连):
    a = 半截.成对(连, "域甲", "域乙", 密钥="成对|正例|重试")
    b = 半截.成对(连, "域甲", "域乙", 密钥="成对|正例|重试")
    assert b["幂等"] is True
    assert b["对号"] == a["对号"]
    assert 半截.活对数(连) == 1


def test_正例经接口落活对(client):
    r = client.post("/对端成对", json={"密钥": "成对|正例|接口"}).json()
    assert r["ok"] is True
    rows = client.get("/对端口").json()
    本 = [x for x in rows if x["对号"] == r["对号"]][0]
    assert 本["活对徽"] == "活对"
    assert 本["甲端有无"] == 1 and 本["乙端有无"] == 1
    概 = client.get("/总览").json()
    assert 概["活对"] == sum(1 for x in rows if x["活"] == 1)
