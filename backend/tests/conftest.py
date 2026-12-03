import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

后端根 = Path(__file__).resolve().parent.parent
if str(后端根) not in sys.path:
    sys.path.insert(0, str(后端根))

from app.main import app  # noqa: E402


@pytest.fixture()
def 库(tmp_path, monkeypatch):
    """独立临时库 + 预置两域；对端半截回滚表一并建好。"""
    monkeypatch.setenv("数据目录", str(tmp_path))
    import app.db as dbmod
    from app import seed

    dbmod.数据目录 = Path(tmp_path)
    dbmod.库路径 = Path(tmp_path) / "桥纽.db"
    seed.初始化库()
    return dbmod


@pytest.fixture()
def client(库):
    return TestClient(app)


@pytest.fixture()
def 连(库):
    from app.db import 连接

    c = 连接()
    yield c
    c.close()
