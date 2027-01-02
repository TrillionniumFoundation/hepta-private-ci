"""Bounded caller-visible work and cooperative checkpoints; no global budget."""
from contextlib import contextmanager
from fractions import Fraction


class _Run:
    def __init__(self, work, checkpoint):
        self.work, self.checkpoint = work, checkpoint

    def tick(self, stage):
        self.work["stage"] = stage
        self.work["checkpoint_calls"] += 1
        self.checkpoint()

    def ratio(self, numerator, denominator=1):
        self.work["fraction_calls"] += 1
        return Fraction(numerator, denominator)

    def add(self, left, right):
        self.work["fraction_add_attempts"] += 1
        return left + right

    def sub(self, left, right):
        self.work["fraction_sub_attempts"] += 1
        return left - right

    def finish(self, result):
        self.work["result_ready"] = True
        self.tick("before_return")
        self.work["completed"] = True
        return result


@contextmanager
def operation(work, checkpoint, name):
    if type(work) is not dict or work:
        raise TypeError("fresh caller-owned work dictionary required")
    if not callable(checkpoint):
        raise TypeError("caller-owned checkpoint required")
    work.update(schema="hepta.two-moment.work.v1", operation=name, stage="entry",
        completed=False, result_ready=False, checkpoint_calls=0,
        integer_inputs_admitted=0, max_admitted_input_bits=0,
        catalog_entries_checked=0, catalog_characters_reserved=0,
        hash_constructions=0, hash_update_attempts=0, hash_bytes_submitted=0,
        hash_finalizations=0, state_checks=0,
        local_append_arithmetic_completed=0, ell_doublings=0,
        integer_sqrt_calls=0, fraction_calls=0, fraction_add_attempts=0,
        fraction_sub_attempts=0, objects_created=0,
        scope=None, input_statistics=None, observation=None, statistics=None, stitch=None, intervals=None)
    run = _Run(work, checkpoint)
    try:
        run.tick("entry")
        yield run
    except BaseException as primary:
        try:
            primary.two_moment_work = work
        except BaseException:
            pass
        raise


def uint(value, maximum, label, run):
    if type(value) is not int:
        raise TypeError(label + ": exact integer required")
    if not 0 <= value <= maximum:
        raise ValueError(label + ": outside the bounded domain")
    run.work["integer_inputs_admitted"] += 1
    run.work["max_admitted_input_bits"] = max(
        run.work["max_admitted_input_bits"], value.bit_length())
    return value
