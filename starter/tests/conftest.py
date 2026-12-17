"""Chuẩn bị dữ liệu cho test. Nếu pipeline của bạn chưa hoàn thành (Buổi 2),
dùng warehouse checkpoint để vẫn làm được các buổi sau."""
import os
import shutil
import warnings

import pytest

os.environ.setdefault("FINRECON_LLM", "mock")


@pytest.fixture(scope="session", autouse=True)
def warehouse():
    from finrecon.config import PATHS
    from finrecon.data_gen import generate
    from finrecon.etl.pipeline import run
    generate()
    try:
        return run(echo=False)
    except NotImplementedError as e:
        warnings.warn(f"Pipeline chưa xong ({e}) -> dùng checkpoints/finrecon.db")
        PATHS.ensure()
        shutil.copyfile(PATHS.root / "checkpoints" / "finrecon.db", PATHS.warehouse)
        return None
