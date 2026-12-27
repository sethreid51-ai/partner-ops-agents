import pytest

from partnerops.config import load_program
from partnerops.evidence import EvidenceLedger
from partnerops.store import OversightLog


@pytest.fixture
def program():
    return load_program()


@pytest.fixture
def ledger():
    return EvidenceLedger()


@pytest.fixture
def log(tmp_path):
    lg = OversightLog(tmp_path / "log.sqlite3")
    yield lg
    lg.close()
