import copy
import json
from datetime import date
from pathlib import Path

import pytest

from intake.agent import IntakeAgent

EX = Path(__file__).resolve().parent.parent / "examples"


def load(name):
    return json.loads((EX / (name + ".json")).read_text(encoding="utf-8"))


@pytest.fixture
def agent(tmp_path):
    return IntakeAgent(tmp_path, clock=lambda: "2026-01-01T00:00:00+00:00", today=lambda: date(2026, 1, 15))


@pytest.fixture
def base():
    return copy.deepcopy(load("meeting_summariser"))
