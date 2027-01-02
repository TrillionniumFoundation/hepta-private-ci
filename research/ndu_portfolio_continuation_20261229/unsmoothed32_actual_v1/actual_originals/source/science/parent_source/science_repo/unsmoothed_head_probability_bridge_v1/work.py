"""Closed row/batch counters; caller-owned observations are not authority."""
ROW_LIMITS = (
    ("word_decode", 256), ("gate", 256), ("division", 256),
    ("sort_compare", 1793), ("sort_assign", 2048), ("sort_pass", 8),
    ("increment", 255), ("checkpoint", 289), ("source_fraction", 1),
    ("output_fraction", 256),
)
MAX_ROWS = 64
ROW_UNITS = 5418
BATCH_UNITS = 346754
INTEGER_BITS = 1099


class BridgeError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class BridgeBudget(BridgeError):
    pass


class Meter:
    def __init__(self, destination, checkpoint, *, batch, operation_limit):
        if type(destination) is not dict or destination:
            raise TypeError("fresh caller-owned work dictionary required")
        self.destination, self.callback = destination, checkpoint
        self.batch, self.maximum_rows = batch, MAX_ROWS if batch else 1
        self.row_caps = dict(ROW_LIMITS)
        self.caps = {k: v * self.maximum_rows for k, v in self.row_caps.items()}
        if batch:
            self.caps["checkpoint"] += 2
        self.counts = {k: 0 for k, _ in ROW_LIMITS}
        self.attempts = dict(self.counts)
        self.units = self.attempted_units = self.maximum_integer_bits = 0
        self.rows_attempted = self.rows_completed = 0
        self.active = None
        self.stage, self.last_operation = "entry", None
        self.return_ready = False
        self.failure = None
        self.retention_failed = False
        maximum = BATCH_UNITS if batch else ROW_UNITS
        self.limit = maximum
        self.destination["completed_rows"] = []
        self.sync()
        try:
            if not callable(checkpoint):
                raise BridgeError("CHECKPOINT_REQUIRED")
            if operation_limit is not None:
                if type(operation_limit) is not int or not 0 <= operation_limit <= maximum:
                    raise BridgeError("OPERATION_LIMIT")
                self.limit = operation_limit
            self.sync()
        except BaseException as exc:
            self.fail(exc)
            raise

    def take(self, kind, *, row=True):
        self.last_operation = kind
        self.attempted_units += 1
        self.attempts[kind] += 1
        active = self.active if row else None
        if active is not None:
            active["attempts"][kind] += 1
        if (self.units >= self.limit or self.counts[kind] >= self.caps[kind]
                or (active is not None and active["counts"][kind] >= self.row_caps[kind])):
            raise BridgeBudget("WORK_LIMIT")
        self.units += 1
        self.counts[kind] += 1
        if active is not None:
            active["counts"][kind] += 1

    def bound(self, value):
        if type(value) is not int:
            raise BridgeError("INTEGER_TYPE")
        bits = abs(value).bit_length()
        self.maximum_integer_bits = max(self.maximum_integer_bits, bits)
        if self.active is not None:
            self.active["maximum_integer_bits"] = max(
                self.active["maximum_integer_bits"], bits)
        if bits > INTEGER_BITS:
            raise BridgeError("INTEGER_WIDTH")
        return value

    def check(self, stage, *, row=True):
        self.stage = stage
        self.take("checkpoint", row=row)
        self.sync()
        self.callback()

    def begin(self, index):
        self.rows_attempted += 1
        if self.rows_attempted > self.maximum_rows:
            raise BridgeError("ROW_COUNT")
        self.active = dict(index=index, axis_length=None, source_words_seen=[],
            source_common_units_sum=0, exact_source_sum=None, counts_partial=[],
            words_decoded=0, gates_passed=0, divisions_completed=0,
            maximum_integer_bits=0, arithmetic_complete=False,
            final_checkpoint_passed=False, counts={k: 0 for k, _ in ROW_LIMITS},
            attempts={k: 0 for k, _ in ROW_LIMITS})

    def row_snapshot(self):
        if self.active is None:
            return None
        a = self.active
        return dict(index=a["index"], axis_length=a["axis_length"],
            source_words_seen=tuple(a["source_words_seen"]),
            source_common_units_sum=str(a["source_common_units_sum"]),
            exact_source_sum=a["exact_source_sum"],
            counts_partial=tuple(a["counts_partial"]),
            words_decoded=a["words_decoded"], gates_passed=a["gates_passed"],
            divisions_completed=a["divisions_completed"],
            maximum_integer_bits=a["maximum_integer_bits"],
            arithmetic_complete=a["arithmetic_complete"],
            final_checkpoint_passed=a["final_checkpoint_passed"],
            by_kind=dict(a["counts"]), attempted_by_kind=dict(a["attempts"]))

    def sync(self):
        self.destination.update(schema="unsmoothed-head-bridge-work.v1", entered=1,
            profile="MULTIMODAL_64_ROWS" if self.batch else "ONE_COMPLETE_ROW",
            row_cap=self.maximum_rows, rows_attempted=self.rows_attempted,
            rows_completed=self.rows_completed, reserved_units=self.units,
            attempted_units=self.attempted_units, operation_limit=self.limit,
            by_kind=dict(self.counts), attempted_by_kind=dict(self.attempts),
            maximum_integer_bits=self.maximum_integer_bits, stage=self.stage,
            last_operation=self.last_operation,
            active_row=self.row_snapshot(), return_ready=self.return_ready,
            first_failure=self.failure, retention_failed=self.retention_failed,
            counter_scope="bounded algorithm groups, not CPU instructions or fees",
            measured_host_cost=None, producer_error_bound=None,
            ideal_head_error_bound=None, execution_permission="DENY_ALL")

    def fail(self, exc):
        self.return_ready = False
        try:
            if self.failure is None:
                self.failure = dict(type=type(exc).__name__[:96],
                    code=exc.code if type(exc) in (BridgeError, BridgeBudget) else "EXTERNAL_EXCEPTION",
                    stage=self.stage, operation=self.last_operation)
            self.sync()
        except BaseException:
            self.retention_failed = True
            try:
                self.destination["retention_failed"] = True
            except BaseException:
                pass
