"""One new, explicitly budgeted two-version bank; no legacy owner migration."""
from dataclasses import dataclass
from pathlib import Path

from durable_state_v1.budget_types import Cost

VERSION = "hepta.real-is-output-bank.optimized.v2"
PURPOSE = "OFFLINE_SAME_TARGET_OUTPUT_BANK"
MEMBERS = ("image0", "speech0", "image1", "speech1")
KINDS = ("image", "speech", "image", "speech")
BATCHES = ("is-bank.setup", "is-bank.initialize", "is-bank.readout", "is-bank.close")
AXES = ("dense_macs", "neural_calls", "events", "output_bytes")
INITIAL = (2477056, 8, 184, 39040)
OPERATIONS = 12
RETAINED = 64 << 20
MANIFEST_SHA = "b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998"
CHECKPOINTS = {
    "image": "d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185",
    "speech": "3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018",
}
INPUTS = {
    "image": "091a076d33f70403c1e42e65b908d46c9420d7cc0bf3a14708643cb27906ef3d",
    "speech": "df526ae97249b368007cf649fc7fb3fb7fb4783e6c2f7cb8feaf3a3422645ce2",
}
QUOTES = {
    ("image", "initialize"): (254464, 1, 28, 0),
    ("image", "readout"): (58368, 1, 0, 3136),
    ("speech", "initialize"): (655360, 1, 64, 0),
    ("speech", "readout"): (270336, 1, 0, 16384),
}
PARAMETERS = {"image": 68592, "speech": 285024}
ELEMENTS = {"image": 784, "speech": 4096}
SHAPES = {"image": (1, 28, 28), "speech": (1, 4096)}
BANK_CAP, EDIT_CAP, RECEIPT_CAP = 196608, 131072, 262144
MODEL_SNAPSHOT_CAP, CONTROL_SNAPSHOT_CAP, EMISSION_CAP = 262144, 1048576, 65536
SOURCE_CAP, TRACE_FILES, TRACE_BYTES = 65536, 64, 16 << 20
PRICE = (100, 1000000, 100000, 100)
RESOURCE_PRICE = 278009600
EDIT_NAME = "decoder.2.bias"
EDIT_RULE = "cpu_float32_add_exact_binary_scalar_1_over_16"


def need(ok, code):
    if not ok:
        raise ValueError(code)


def identifier(value):
    need(type(value) is str and 1 <= len(value) <= 96
         and all(c.isascii() and (c.isalnum() or c in "_.:-") for c in value),
         "BANK_IDENTIFIER")
    return value


def sha_field(value):
    need(type(value) is str and len(value) == 64
         and all(c in "0123456789abcdef" for c in value), "BANK_SHA256")
    return value


@dataclass(frozen=True)
class BankRequest:
    run_id: str
    repo: str
    private_inputs: str
    expected_source_generation: str
    pre_owner_bytes_cap: int
    post_owner_bytes_cap: int

    def validate(self):
        identifier(self.run_id)
        sha_field(self.expected_source_generation)
        for cap in (self.pre_owner_bytes_cap, self.post_owner_bytes_cap):
            need(type(cap) is int and 1 <= cap <= 2359296,
                 "PREDECLARED_OPTIMIZED_OWNER_BYTES")
        for value in (self.repo, self.private_inputs):
            need(type(value) is str and 0 < len(value) <= 4096
                 and "\0" not in value and Path(value).is_absolute(),
                 "EXPLICIT_ABSOLUTE_INPUT_ROOT")
        return self


@dataclass(frozen=True)
class SealedBank:
    bank_raw: bytes
    edit_raw: bytes
    receipt_raw: bytes

    def __post_init__(self):
        for value, cap in ((self.bank_raw, BANK_CAP), (self.edit_raw, EDIT_CAP),
                           (self.receipt_raw, RECEIPT_CAP)):
            need(type(value) is bytes and 0 < len(value) <= cap, "SEALED_BANK_BYTES")


def limits():
    return Cost(**dict(zip(AXES, INITIAL)))


def resource_record():
    return dict(schema="hepta.real-is-bank-resource-profile.v1", members=MEMBERS,
        axes=AXES, initial=INITIAL, maximum_operations=OPERATIONS,
        maximum_retained_bytes=RETAINED, quotes=[
            [kind, action, QUOTES[kind, action]]
            for kind in ("image", "speech") for action in ("initialize", "readout")],
        resource_price_ticks=PRICE, declared_resource_price=RESOURCE_PRICE,
        full_monetary_fee=None, native_solver_calls=0, training_calls=0,
        existing_run_credit_reused=False, logical_members_including_controller=5,
        os_process_count_claim=None, future_h36_admission=None)
