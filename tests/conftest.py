import pytest

from repository import StoreRepository
from setup_db import initialize


@pytest.fixture
def repo(tmp_path):
    db = tmp_path / 'test.db'
    initialize(str(db))
    return StoreRepository(str(db))
