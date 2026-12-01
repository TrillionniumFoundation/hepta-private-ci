"""Small public replay contract and one restoration transaction; no torch import."""
ARMS = ("KEEP", "KEEP_ICL16", "FULL", "KEY_ONLY", "VALUE_ONLY")
WORDINGS = ("train", "qa", "arrow", "word_answer")
PREFIX = "model.layers.14.mlp."
GATE = PREFIX + "gate_proj.weight"
UP = PREFIX + "up_proj.weight"
DOWN = PREFIX + "down_proj.weight"
NAMES = (GATE, UP, DOWN)
WIDTH, INTERMEDIATE, UNIT = 896, 4864, 4234
SHAPES = {GATE: (INTERMEDIATE, WIDTH), UP: (INTERMEDIATE, WIDTH),
          DOWN: (WIDTH, INTERMEDIATE)}


def selected_names(arm):
    if arm not in ARMS:
        raise ValueError("undeclared arm")
    return {"KEEP": (), "KEEP_ICL16": (), "FULL": NAMES,
            "KEY_ONLY": (GATE, UP), "VALUE_ONLY": (DOWN,)}[arm]


def expected_indices(name):
    if name in (GATE, UP):
        return tuple(UNIT * WIDTH + j for j in range(WIDTH))
    if name == DOWN:
        return tuple(j * INTERMEDIATE + UNIT for j in range(WIDTH))
    raise ValueError("undeclared parameter")


def validate_descriptor(name, shape, indices):
    if (name not in NAMES or tuple(shape) != SHAPES[name]
            or type(indices) not in (tuple, list)
            or any(type(i) is not int for i in indices)
            or tuple(indices) != expected_indices(name)):
        raise ValueError("not exactly the stored layer14/unit4234 vector")


def error_record(exc):
    return {"type": type(exc).__name__, "message": str(exc)[:1000]}


class CellFailure(RuntimeError):
    pass


def run_transaction(arm, apply, evaluate, restore_verify, emit, work):
    """Always attempt one exact-copy restoration, including partial apply failure.

    Callbacks are reviewed local code, not caller-supplied plugin capabilities.
    A successful evaluation and a successful restoration are separate facts.
    The surrounding runner owns durable files and the process/resource budget.
    """
    selected_names(arm)
    if type(work) is not dict or work:
        raise ValueError("new empty cell work record required")
    work.update(arm=arm, apply_started=False, apply_returned=False,
                evaluation_returned=False, restoration_attempted=False,
                restoration_verified=False, transaction_returned=False)
    value = None
    primary = restore_error = emit_error = None
    try:
        emit(work)
        work["apply_started"] = True
        apply(arm)
        work["apply_returned"] = True
        emit(work)
        value = evaluate()
        work["evaluation_returned"] = True
    except BaseException as exc:
        primary = exc
        work["primary_error"] = error_record(exc)
    finally:
        # No budget/log call is allowed to skip this restoration attempt.
        work["restoration_attempted"] = True
        try:
            restoration = restore_verify()
            if isinstance(restoration, dict):
                work["restoration"] = restoration
            if not isinstance(restoration, dict) or restoration.get("verified") is not True:
                raise ValueError("restore callback did not establish whole-parameter equality")
            work["restoration_verified"] = True
        except BaseException as exc:
            restore_error = exc
            work["restoration_error"] = error_record(exc)
        try:
            emit(work)
        except BaseException as exc:
            emit_error = exc
            work["retention_error"] = error_record(exc)
    if primary is not None or restore_error is not None or emit_error is not None:
        raise CellFailure("cell did not return with verified restoration; inspect retained work")
    work["transaction_returned"] = True
    return value
