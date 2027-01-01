"""Canonical stopping ABI and owned HIA transport; no Python execution fallback."""
import hashlib
import json
from math import gcd
from pathlib import Path
import platform
import struct
import sys

from ..lattice_stopping_20261231 import weights
from ..numeric_belief_native_20261231 import hia_loader, native_f32_patch_adapter

SCHEMA = "hepta.lattice-stopping-native.v1"
FUNCTION = "lattice_stopping_step"
INPUT_BYTES = 624
OUTPUT_BYTES = 96
NONE = 0xffffffff


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("bounded exact integer required")
    return value


def canonical_head(head):
    if type(head) is not weights.Head:
        raise ValueError("complete immutable typed head required")
    return weights.load_head(head.dumps())


def pack_input(head, state, operation=0):
    head = canonical_head(head)
    _integer(state, 0, 8)
    _integer(operation, 0, 2)
    document = json.loads(head.dumps())
    denominator = 140*head.cost_denominator
    data = bytearray(INPUT_BYTES)
    struct.pack_into("<4s7IQII", data, 0, b"LSC1", 1, 9, head.cost_numerator,
                     head.cost_denominator, state, operation, 0, denominator, 64, 0)
    for index in range(9):
        belief = document["initial_domain"]["beliefs"][index]
        action = document["actions"][index]
        children = document["children"][index] or [NONE, NONE]
        probability = document["positive_observation"][index]
        scaled, remainder = divmod(head.value_numerators[index]*denominator, head.value_denominator)
        if remainder:
            raise ValueError("head value is not representable in the declared integer ABI")
        struct.pack_into("<10IQ4I", data, 48+64*index,
                         *belief, action, *children, document["expected_steps"]["numerators"][index],
                         *probability, document["success_probability"]["numerators"][index], 0,
                         scaled, 0, 0, 0, 0)
    return bytes(data)


def pack_output(fill=0xa5):
    _integer(fill, 0, 255)
    return bytes([fill])*OUTPUT_BYTES


def reference(payload, before):
    """Canonical-head oracle, separate from the generated HIA validation graph."""
    if type(payload) is not bytes or type(before) is not bytes:
        raise TypeError("exact byte buffers required")
    if len(payload) != INPUT_BYTES or len(before) != OUTPUT_BYTES:
        return 10, before
    magic, version, count, n, d, state, operation, reserved, denominator, width, tail = struct.unpack_from(
        "<4s7IQII", payload)
    if (magic != b"LSC1" or version != 1 or count != 9 or state > 8 or operation > 2
            or reserved or width != 64 or tail):
        return 10, before
    if (d == 0 or n == 0 or gcd(n, d) != 1
            or n*2564 < 27*d or n*332 >= 9*d):
        return 11, before
    head = weights.authored_head(n, d)
    if payload != pack_input(head, state, operation):
        return 12, before
    initial = weights.query(head, state)
    if operation and initial["action"] != 2:
        return 13, before
    target = state if operation == 0 else state-1 if operation == 1 else state+1
    answer = weights.query(head, target)
    value, remainder = divmod(answer["value"][0]*denominator, answer["value"][1])
    if remainder:
        raise ValueError("oracle value conversion was not exact")
    children = answer["children"] or [NONE, NONE]
    return 0, struct.pack("<4s5IQQ14I", b"LSR1", 1, state, target, operation, answer["action"],
                          value, denominator, *answer["expected_steps"], *answer["success_probability"],
                          *answer["positive_observation"], *children, 1, 0, 0, 0, 0, 0)


def decode_output(payload):
    if type(payload) is not bytes or len(payload) != OUTPUT_BYTES:
        raise ValueError("complete LSR1 output bytes required")
    fields = struct.unpack("<4s5IQQ14I", payload)
    magic, version, old, new, operation, action, numerator, denominator = fields[:8]
    steps_n, steps_d, success_n, success_d, plus_n, plus_d, minus, plus, commit, *reserved = fields[8:]
    if (magic != b"LSR1" or version != 1 or old > 8 or new > 8 or operation > 2 or action > 2
            or not denominator or numerator > denominator or steps_d != 35 or success_d != 28
            or not plus_d or plus_n > plus_d or commit != 1 or any(reserved)):
        raise ValueError("noncanonical numerical result")
    if (operation == 0 and old != new or operation == 1 and old != new+1
            or operation == 2 and new != old+1):
        raise ValueError("result state transition differs from the requested event")
    if (action != weights.ACTIONS[new] or steps_n != weights.EXPECTED_STEPS_NUMERATORS[new]
            or success_n != weights.SUCCESS_NUMERATORS[new]
            or (plus_n, plus_d) != weights.OBSERVATION_PLUS[new]
            or operation and weights.ACTIONS[old] != 2):
        raise ValueError("result fields differ from the declared grid semantics")
    children = None if minus == plus == NONE else [minus, plus]
    if ((action == 2 and (new not in range(1, 6) or children != [new-1, new+1]))
            or (action != 2 and children is not None)):
        raise ValueError("result child encoding differs from the declared action")
    return dict(state_before=old, state_after=new, operation=operation, action=action,
                value=[numerator, denominator], expected_steps=[steps_n, steps_d],
                success_probability=[success_n, success_d], positive_observation=[plus_n, plus_d],
                children=children, numerical_record_complete=True)


def runtime_sources():
    root = Path(__file__).resolve().parents[3]
    files = [Path(__file__), Path(__file__).with_name("build.py"),
             Path(__file__).with_name("lattice_stopping.hepta"), Path(weights.__file__),
             Path(hia_loader.__file__), Path(native_f32_patch_adapter.__file__),
             Path(__file__).parent.parent/"numeric_belief_native_20261231/build_bayes_q30.py"]
    for package in ("tools", "tools.hcsn", "tools.hcsn.lattice_stopping_20261231",
                    "tools.hcsn.numeric_belief_native_20261231", __package__):
        filename = getattr(sys.modules.get(package), "__file__", None)
        if filename:
            files.append(Path(filename))
    if any(not path.resolve().is_relative_to(root) for path in files):
        raise ValueError("runtime dependency escaped the frozen source tree")
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}


SOURCE_ID = hashlib.sha256(json.dumps(dict(schema=SCHEMA, sources=runtime_sources()),
                                     sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class NativeStopping(native_f32_patch_adapter.NativeProgram):
    def __init__(self, hepta_root, workdir):
        default = weights.authored_head()
        payload = pack_input(default, 3)
        bad_magic = b"BAD!"+payload[4:]
        terminal = pack_input(default, 7, 2)
        examples = ((payload, 0), (bad_magic, 10), (terminal, 13))
        cases = [dict(function=FUNCTION, arguments=[{"bytes_hex": p.hex()},
                     {"bytes_hex": pack_output().hex()}],
                     expected=dict(status="returned", values=[code])) for p, code in examples]
        self.calls = []
        super().__init__(hepta_root, workdir, FUNCTION,
                         Path(__file__).with_name("lattice_stopping.hepta").read_bytes(), cases, 1024)
        try:
            self.runtime_manifest = dict(schema=SCHEMA, source_id=SOURCE_ID, sources=runtime_sources(),
                image=self.receipt["native_image"], installation=self.receipt["installation"],
                environment=dict(python=sys.version, implementation=platform.python_implementation(),
                                 executable=sys.executable, machine=platform.machine(),
                                 system=platform.system(), byteorder=sys.byteorder, pointer_bytes=struct.calcsize("P")))
            self.runtime_id = hashlib.sha256(json.dumps(self.runtime_manifest, sort_keys=True,
                                                       separators=(",", ":")).encode()).hexdigest()
        except BaseException:
            self.close()
            raise

    def invoke(self, payload, before=None, request_key=None):
        before = pack_output() if before is None else before
        if type(payload) is not bytes or type(before) is not bytes:
            raise TypeError("native ABI consumes exact byte buffers")
        code, after, receipt = self.run(payload, before, (), request_key)
        if type(code) is not int or code not in (0, 10, 11, 12, 13):
            raise RuntimeError("unexpected native return code")
        self.calls.append(dict(input=native_f32_patch_adapter.identity(payload),
                               before=native_f32_patch_adapter.identity(before),
                               after=native_f32_patch_adapter.identity(after), status=code,
                               runtime_id=self.runtime_id, request_key=request_key,
                               native_receipt=receipt))
        return code, after, receipt

    def step(self, head, state, operation=0, request_key=None):
        head = canonical_head(head)
        payload = pack_input(head, state, operation)
        code, after, receipt = self.invoke(payload, request_key=request_key)
        if code:
            raise ValueError("native stopping request rejected with code "+str(code))
        result = decode_output(after)
        if result["state_before"] != state or result["operation"] != operation:
            raise RuntimeError("native output request binding differs")
        row = 48+64*result["state_after"]
        stored_value = [struct.unpack_from("<Q", payload, row+40)[0],
                        struct.unpack_from("<Q", payload, 32)[0]]
        if result["value"] != stored_value:
            raise RuntimeError("native output differs from the complete stored head value")
        return dict(head_identity=head.identity, runtime_id=self.runtime_id, result=result,
                    native_receipt=receipt, input_sha256=hashlib.sha256(payload).hexdigest())
