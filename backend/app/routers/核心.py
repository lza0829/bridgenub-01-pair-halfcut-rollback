from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import 连接
from app.modules import 桥纽栈
from app.modules import 对端半截回滚 as 半截

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


@api.get("/健康")
def 健康():
    return {"ok": True, "服务": "桥纽"}


@api.get("/总览")
def 总览():
    c = 连接()
    try:
        return 桥纽栈.总览(c)
    finally:
        c.close()


@api.get("/空桩")
def 空桩列表():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 空桩 ORDER BY 名").fetchall()]
    c.close()
    return rows


@api.get("/网域袋")
def 列域():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 网域袋 ORDER BY 入册时, 域号").fetchall()]
    c.close()
    return rows


@api.get("/对端口")
def 列对():
    # 甲端/乙端分列并各自带 有无 旗标；活对徽与 活对数 同源，不在前端本地加减。
    c = 连接()
    try:
        return 半截.视图(c)
    finally:
        c.close()


@api.get("/对端附着")
def 列附着():
    c = 连接()
    try:
        return 半截.域附着(c)
    finally:
        c.close()


@api.get("/半截错配")
def 列错配():
    c = 连接()
    try:
        return 半截.错配(c)
    finally:
        c.close()


@api.get("/桥盘台")
def 列桥():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 桥盘台 ORDER BY 建时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/挂缆单")
def 列缆():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 挂缆单 ORDER BY 挂时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/通断试")
def 列试():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 通断试 ORDER BY 记时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/拆缆账")
def 列拆():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 拆缆账 ORDER BY 记时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/桥纽核")
def 核():
    c = 连接()
    try:
        return 桥纽栈.桥纽核(c)
    finally:
        c.close()


@api.get("/拆缆账旁听")
def 旁听():
    # 半截错配在拆缆账旁就地单独点名，不把邻域票串进本账。
    c = 连接()
    try:
        return 半截.旁听(c)
    finally:
        c.close()


@api.post("/演示清台")
def 清台():
    c = 连接()
    try:
        return 桥纽栈.演示清台(c)
    finally:
        c.close()


@api.post("/演示成对")
def 成对():
    c = 连接()
    try:
        return 桥纽栈.演示成对(c)
    except 桥纽栈.桥纽异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 对端成对体(BaseModel):
    甲域: str = "域甲"
    乙域: str = "域乙"
    甲端: str = ""
    乙端: str = ""
    密钥: str = ""
    故障: str = ""
    持锁秒: float = 0.0


@api.post("/对端成对")
def 对端成对(body: 对端成对体):
    """半截演示/正例共用入口：故障注入只让整票回滚，成功必四票齐。"""
    c = 连接()
    try:
        return 桥纽栈.对端成对(
            c, body.甲域, body.乙域, body.甲端, body.乙端, body.密钥, body.故障,
            body.持锁秒,
        )
    except 桥纽栈.桥纽异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 造残体(BaseModel):
    甲域: str = "域甲"
    乙域: str = "域乙"
    密钥: str = ""
    甲端: str = ""
    乙端: str = ""
    伪活: bool = False
    故障: str = "甲落乙回"


@api.post("/造半截残端")
def 造残(body: 造残体):
    c = 连接()
    try:
        return 半截.造残(
            c, body.甲域, body.乙域, body.密钥, body.甲端, body.乙端,
            body.伪活, body.故障,
        )
    except 半截.半截异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


@api.post("/半截收口")
def 收口():
    c = 连接()
    try:
        return 半截.收口(c)
    finally:
        c.close()


@api.post("/半截清残")
def 清残():
    c = 连接()
    try:
        return 半截.清残(c)
    finally:
        c.close()


class 抽证体(BaseModel):
    对号: str


@api.post("/半截抽证")
def 抽证(body: 抽证体):
    c = 连接()
    try:
        return 半截.抽证(c, body.对号)
    finally:
        c.close()


class 建桥体(BaseModel):
    域号: str = "域甲"


@api.post("/演示建桥")
def 建桥(body: 建桥体):
    c = 连接()
    try:
        return 桥纽栈.演示建桥(c, body.域号)
    except 桥纽栈.桥纽异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 挂缆体(BaseModel):
    桥号: str = ""
    口名: str = ""


@api.post("/挂缆入桥")
def 挂缆(body: 挂缆体):
    c = 连接()
    try:
        return 桥纽栈.挂缆入桥(c, body.桥号, body.口名)
    except 桥纽栈.桥纽异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 忙体(BaseModel):
    缆号: str = ""


@api.post("/占忙点")
def 占忙(body: 忙体):
    c = 连接()
    try:
        return 桥纽栈.占忙点(c, body.缆号)
    except 桥纽栈.桥纽异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 拆体(BaseModel):
    缆号: str


@api.post("/强拆挂缆")
def 强拆(body: 拆体):
    c = 连接()
    try:
        return 桥纽栈.强拆挂缆(c, body.缆号)
    except 桥纽栈.桥纽异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()


class 试体(BaseModel):
    源口: str = ""
    目标口: str = ""


@api.post("/通断一试")
def 一试(body: 试体):
    c = 连接()
    try:
        return 桥纽栈.通断一试(c, body.源口, body.目标口)
    except 桥纽栈.桥纽异常 as e:
        raise HTTPException(400, str(e)) from e
    finally:
        c.close()
