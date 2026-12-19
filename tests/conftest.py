import pytest
from src.db import connect


@pytest.fixture
def con():
    c = connect(":memory:")
    yield c
    c.close()
