"""Exact integer reference for the shared-bound lazy research ledger.

No model, random samples, external owner authorization, or persistence is supplied.
Domain IDs and a shared all-row TV bound are caller-provided mathematical premises.
"""
from dataclasses import dataclass, replace

MAX_U64 = (1 << 64) - 1
MAX_SAMPLES = 1_000_000_000
MAX_RADIUS_BITS = 20
MAX_OUTCOMES = 16


class LedgerError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Bucket:
    clock_id: int
    epoch: int
    bucket_id: int
    outcomes: int
    radius_bits: int


@dataclass(frozen=True, slots=True)
class Clock:
    bucket: Bucket
    tick: int
    cumulative: int


@dataclass(frozen=True, slots=True)
class Row:
    bucket: Bucket
    row_id: int
    samples: int
    drift_units: int
    saved_tick: int
    saved_cumulative: int


@dataclass(frozen=True, slots=True)
class Edit:
    bucket: Bucket
    expected_tick: int
    expected_cumulative: int
    drift_numerator: int
    sampled_row_id: int | None


@dataclass(frozen=True, slots=True)
class Advance:
    clock: Clock
    sampled_row: Row | None


def _require(condition, code):
    if not condition:
        raise LedgerError(code)


def _uint(value, upper, code):
    _require(type(value) is int and 0 <= value <= upper, code)


def _ceil(numerator, denominator):
    return numerator // denominator + (numerator % denominator != 0)


def _bucket(bucket):
    _require(type(bucket) is Bucket, "InvalidBucket")
    for identity in (bucket.clock_id, bucket.epoch, bucket.bucket_id):
        _uint(identity, MAX_U64, "InvalidBucket")
    _uint(bucket.outcomes, MAX_OUTCOMES, "InvalidBucket")
    _require(bucket.outcomes > 0, "InvalidBucket")
    _uint(bucket.radius_bits, MAX_RADIUS_BITS, "InvalidBucket")
    return 1 << bucket.radius_bits


def _clock(clock):
    _require(type(clock) is Clock, "InvalidClock")
    q = _bucket(clock.bucket)
    _uint(clock.tick, MAX_U64, "InvalidClock")
    _uint(clock.cumulative, MAX_U64, "InvalidClock")
    _require(_ceil(clock.cumulative, q) <= clock.tick, "InvalidClock")
    return q


def new_clock(bucket):
    result = Clock(bucket, 0, 0)
    _clock(result)
    return result


def new_row(clock, row_id):
    _clock(clock)
    _uint(row_id, MAX_U64, "InvalidRow")
    return Row(clock.bucket, row_id, 0, 0, clock.tick, clock.cumulative)


def view(clock, row):
    q = _clock(clock)
    _require(type(row) is Row, "InvalidRow")
    _bucket(row.bucket)
    _require(row.bucket == clock.bucket, "Binding")
    _uint(row.row_id, MAX_U64, "InvalidRow")
    _uint(row.samples, MAX_SAMPLES, "InvalidRow")
    _uint(row.drift_units, MAX_U64, "InvalidRow")
    _uint(row.saved_tick, MAX_U64, "InvalidRow")
    _uint(row.saved_cumulative, MAX_U64, "InvalidRow")
    _require(_ceil(row.saved_cumulative, q) <= row.saved_tick, "InvalidRow")
    capacity = row.samples * q
    _require(row.drift_units <= capacity, "InvalidRow")
    _require(clock.tick >= row.saved_tick
             and clock.cumulative >= row.saved_cumulative, "Rollback")
    delta = clock.cumulative - row.saved_cumulative
    elapsed = clock.tick - row.saved_tick
    _require(_ceil(delta, q) <= elapsed, "StepEnvelope")
    units = min(capacity, row.drift_units + row.samples * min(q, delta))
    return replace(row, drift_units=units, saved_tick=clock.tick,
                   saved_cumulative=clock.cumulative)


def advance(clock, edit, sampled_row=None):
    q = _clock(clock)
    _require(type(edit) is Edit, "Binding")
    _uint(edit.drift_numerator, q, "InvalidDrift")
    _bucket(edit.bucket)
    _uint(edit.expected_tick, MAX_U64, "Binding")
    _uint(edit.expected_cumulative, MAX_U64, "Binding")
    _require(edit.bucket == clock.bucket and edit.expected_tick == clock.tick
             and edit.expected_cumulative == clock.cumulative, "Binding")
    if edit.sampled_row_id is None:
        _require(sampled_row is None, "Binding")
        prepared = None
    else:
        _uint(edit.sampled_row_id, MAX_U64, "Binding")
        _require(type(sampled_row) is Row
                 and sampled_row.row_id == edit.sampled_row_id, "Binding")
        materialized = view(clock, sampled_row)
        _require(materialized.samples < MAX_SAMPLES, "SampleLimit")
        prepared = replace(materialized, samples=materialized.samples + 1)
    _require(clock.tick < MAX_U64
             and clock.cumulative <= MAX_U64 - edit.drift_numerator,
             "ArithmeticOverflow")
    next_clock = Clock(clock.bucket, clock.tick + 1,
                       clock.cumulative + edit.drift_numerator)
    if prepared is not None:
        units = min(prepared.samples * q,
                    prepared.drift_units + prepared.samples * edit.drift_numerator)
        prepared = replace(prepared, drift_units=units,
                           saved_tick=next_clock.tick,
                           saved_cumulative=next_clock.cumulative)
    return Advance(next_clock, prepared)

