import importlib.util
import os
from pathlib import Path

import pytest

os.environ.setdefault("AWS_DEFAULT_REGION", "sa-east-1")

SRC = Path(__file__).resolve().parent.parent / "src"


def _load(nome):
    """As três Lambdas têm um arquivo chamado app.py; carregamos cada um com um nome próprio."""
    spec = importlib.util.spec_from_file_location(f"{nome}_app", SRC / nome / "app.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture
def ingest():
    return _load("ingest")


@pytest.fixture
def transform():
    return _load("transform")


@pytest.fixture
def api():
    return _load("api")
