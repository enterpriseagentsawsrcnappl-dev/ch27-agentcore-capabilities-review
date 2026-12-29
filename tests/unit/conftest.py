import pytest

from app.agent import ReviewAgent
from app.llm import OfflineMapper
from app.seed import seed
from app.store import MemoryStore


@pytest.fixture
def store():
    s = MemoryStore()
    seed(s)
    return s


@pytest.fixture
def agent(store):
    return ReviewAgent(store, OfflineMapper())


@pytest.fixture
def user(store):
    return lambda uid: store.get("user", uid)
