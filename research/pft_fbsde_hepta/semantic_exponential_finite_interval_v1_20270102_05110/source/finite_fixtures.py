"""Predeclared rational functional fixtures; no field is built at import."""
from fractions import Fraction as F

from finite_common import Field, Task

TEST_ORDER = (
    "test_01_plan_and_midpoint_proposal",
    "test_02_bytes_and_independent_reader",
    "test_03_complete_stop_and_explicit_cap",
    "test_04_stop_zero_weight_and_single_class",
    "test_05_exponential_enclosure_and_admission",
    "test_06_strict_bytes_and_input_refusals",
    "test_07_reader_uses_current_task_rows",
)
WORK_LIMIT = 2000000
PRACTICAL_UPDATE_CAP = 1
COMPLETE_UPDATE_CAP = 16


def fixture(kind="progress"):
    if kind not in ("progress", "stop", "zero", "inverse", "third_beta"):
        raise ValueError("fixture was not predeclared")
    beta = (F(1, 3), F(1, 3)) if kind == "third_beta" else (F(0), F(0))
    field = Field(((F(-1), F(1)),), beta,
                  ((F(3, 4), F(1, 4)), (F(1, 4), F(3, 4))),
                  F(1), F(1), F(1), F(1, 8))
    task = Task(((F(0),),), (1 if kind == "inverse" else 0,),
                (F(0) if kind == "zero" else F(1),),
                (F(1),), F(1, 2), F(1, 4),
                F(1) if kind == "stop" else F(1, 2))
    return field, task


def single_class_fixture():
    field = Field(((F(1),),), (F(1, 3),), ((F(1),),),
                  F(1), F(1), F(1), F(1, 2))
    task = Task(((F(0),),), (0,), (F(1),), (F(1),),
                F(1, 2), F(1, 4), F(1, 8))
    return field, task


def complete_stop_fixture():
    field = Field(((F(0), F(0)),), (F(0),), ((F(1, 2), F(1, 2)),),
                  F(1), F(1), F(1), F(1, 4))
    task = Task(((F(0),),), (0,), (F(1),), (F(1),),
                F(3, 4), F(1, 2), F(49, 100))
    return field, task
