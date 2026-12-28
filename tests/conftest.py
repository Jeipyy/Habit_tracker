import pytest

from scripts.local import instance


@pytest.fixture(scope="session")
def cluster():
    with instance() as isolated:
        yield isolated


@pytest.fixture
def db(cluster):
    return cluster.database("test")
