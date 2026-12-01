"""DRAFT independent CPython-binary64 reference for six public represent85 calls.

No NumPy, candidate function reuse, FMA, private arrays, tree compilation or
Bellman evaluation. Inputs are frozen synthetic fixture definitions. Controller
values below are hand-derived from predeclared paths, not from native outputs.
This file has no __main__: a reviewed owner must call qualify_case exactly once
per case after the corresponding native process is reaped and outputs closed.
"""
import ctypes
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import struct
import sys

import public_fixture as F

PROFILE = "cpython312-linux-x86_64-separate-binary64-rn85-public-reference-v1"
FILE_CAP = 1 << 20
TOTAL_CAP = 8 << 20
KIND = ("Prior", "PastTransition", "EmissionNoise", "EmissionPair",
        "EmissionSelection", "ObservationProduct", "Normalizer", "Normalization",
        "FilteredMass", "Public43", "FutureTransition", "MaskForecast",
        "LearnedBank", "Assembly")


def word(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def hx(x):
    return "%016x" % word(x)


def native(word_value):
    return struct.unpack("<d", struct.pack("<Q", word_value))[0]


def scalar(value):
    # Byte interpretation of an exactly representable public literal only.
    return native(F.exact_word(value))


def hexes(values):
    return [hx(x) for x in values]


def canonical(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("ascii")


def controller(tick, budget, elapsed, charges, history=(), pending=None):
    records = [{"source_tick": a, "observation_tick": b, "value": y,
                "reliability": r} for a, b, y, r in history]
    return {"tick": tick, "budget": budget, "broken": False, "pending": pending,
            "last_symbol": 0 if not records else 2 * records[-1]["value"] - 1,
            "last_reliability": "1/2" if not records else records[-1]["reliability"],
            "elapsed": elapsed, "charges": charges, "terminal": False,
            "submitted": None, "history": records}


def state_specs(case):
    if case == F.CASE_NAMES[0]:
        return [
            ("A_root", F.initial_controller(), 13877),
            ("A_success_pending",
             controller(2, 1, "3/2", "3/32", [(0, 1, 1, "1/2")], [1, 3]), 13991),
            ("A_deadline_three", controller(6, 0, "6", "9/32",
              [(0, 1, 1, "1/2"), (1, 3, 0, "1"), (3, 5, 1, "1/2")]), 13622),
        ]
    if case == F.CASE_NAMES[1]:
        return [
            ("B_early_wait", controller(1, 3, "1", "+0"), 13877),
            ("B_late_pending", controller(4, 0, "4", "1",
              [(0, 1, 0, "1"), (1, 3, 0, "1")], [3, 5]), 13906),
            ("B_late_three", controller(5, 0, "5", "1",
              [(0, 1, 0, "1"), (1, 3, 0, "1"), (3, 5, 0, "1")]), 13820),
        ]
    raise ValueError("UNDECLARED_CASE")


class ReferenceFailure(Exception):
    pass


class Calculator:
    def __init__(self, case, c, budget, operation_limit=14217):
        self.d = F.definition(case)
        self.table = [[scalar(x) for x in F.table(case, t)] for t in range(6)]
        self.coordinates = [scalar(x) for x in self.d["coordinates"]]
        self.confusion = [scalar(x) for x in self.d["confusion"]]
        self.c = c
        self.budget = budget
        self.operation_limit = operation_limit
        self.r = {
            "schema": "hepta-rn85-independent-reference-return-v1",
            "profile": PROFILE, "case": case, "controller": c,
            "complete": False, "error": None, "phase": "BEGIN",
            "failed_phase": None, "attempted": 0, "computed": 0, "returned": 0,
            "primitive_counts": dict.fromkeys(("add", "sub", "mul", "div"), 0),
            "last_operation": None, "mask_predicates": 0, "emission_predicates": 0,
            "history_index_complete": False, "history_index": {},
            "calls": [[0, 0, 0] for _ in KIND], "stages": [],
            "current": None, "mass": None, "public": None, "bank": None,
            "words": None, "horizons": None, "forecasts": {},
        }
        self.values = []

    def begin(self, kind, label, tick):
        k = KIND.index(kind)
        self.r["phase"] = label
        self.r["calls"][k][0] += 1
        self.r["current"] = {"kind": k, "label": label, "tick": tick,
                             "output_index": 0, "inner_index": 0, "values": [],
                             "scratch": [], "accumulator": None,
                             "last_product": None, "complete_words_available": False}

    def finish(self, values):
        c = self.r["current"]
        c["values"] = hexes(values)
        c["complete_words_available"] = True
        self.r["calls"][c["kind"]][1] += 1
        stage = {"kind": c["kind"], "label": c["label"], "tick": c["tick"],
                 "words": list(c["values"])}
        self.r["pending_return"] = stage
        if len(values) > 85 or len(self.r["stages"]) >= 48:
            raise ReferenceFailure("PREFIX_CAP")
        if not all(math.isfinite(x) for x in values):
            raise ReferenceFailure("NONFINITE_STAGE")
        self.r["stages"].append(stage)
        self.r["calls"][c["kind"]][2] += 1
        self.r["pending_return"] = None
        self.budget()

    def op(self, name, a, b):
        self.r["attempted"] += 1
        call = {"index": self.r["attempted"], "operator": name,
                "left": hx(a), "right": hx(b), "word": None, "error": None}
        self.r["last_operation"] = call
        if self.r["attempted"] > self.operation_limit:
            call["error"] = "OperationBudget"
            raise ReferenceFailure("OperationBudget")
        # Each statement is a separate CPython float operation. In particular
        # an intermediate product is a Python object before the following add.
        if name == "add":
            value = a + b
        elif name == "sub":
            value = a - b
        elif name == "mul":
            value = a * b
        elif name == "div":
            value = a / b
        else:
            raise ReferenceFailure("OPERATOR")
        call["word"] = hx(value)  # Preserve actual returned word before gate.
        self.r["computed"] += 1
        self.r["primitive_counts"][name] += 1
        if not math.isfinite(value):
            call["error"] = "NonFinite"
            raise ReferenceFailure("NonFinite")
        self.r["returned"] += 1  # Finite interface deliveries, distinct from computed.
        return value

    def transition(self, mass, tick, future):
        self.begin("FutureTransition" if future else "PastTransition",
                   "SOURCE_FUTURE_MATMUL" if future else "SOURCE_PAST_MATMUL", tick)
        answer = []
        c = self.r["current"]
        for j in range(33):
            c["output_index"] = j
            acc = 0.0
            c["accumulator"] = hx(acc)
            for i in range(33):
                c["inner_index"] = i
                product = self.op("mul", mass[i], self.table[tick][33 * i + j])
                c["last_product"] = hx(product)
                acc = self.op("add", acc, product)
                c["accumulator"] = hx(acc)
            answer.append(acc)
            c["values"].append(hx(acc))
            self.budget()
        self.finish(answer)
        return answer

    def emission(self, due, reliability):
        self.begin("EmissionNoise", "SOURCE_LAZY_NOISE_ARRAY", due)
        x = self.op("sub", 1.0, reliability)
        self.r["current"]["scratch"].append(hx(x))
        y = self.op("sub", 1.0, reliability)
        self.r["current"]["scratch"].append(hx(y))
        noise = [reliability, x, y, reliability]
        self.finish(noise)
        self.begin("EmissionPair", "SOURCE_LAZY_EMISSION_2X2", due)
        pair = []
        c = self.r["current"]
        for row in range(2):
            for col in range(2):
                c["output_index"] = 2 * row + col
                c["inner_index"] = 0
                a = self.op("mul", noise[2 * row], self.confusion[col])
                c["accumulator"] = hx(a)
                c["inner_index"] = 1
                b = self.op("mul", noise[2 * row + 1], self.confusion[2 + col])
                c["last_product"] = hx(b)
                v = self.op("add", a, b)
                pair.append(v)
                c["values"].append(hx(v))
        self.finish(pair)
        self.begin("EmissionSelection", "SOURCE_COORDINATES_GT_ZERO_SELECT", due)
        selected = []
        for i in range(33):
            self.r["current"]["output_index"] = i
            row = 1 if self.coordinates[i] > 0.0 else 0
            selected.extend(pair[2 * row:2 * row + 2])
            self.r["current"]["values"] = hexes(selected)
            self.r["emission_predicates"] += 1
        self.finish(selected)
        return selected

    def sum33(self, values, due):
        self.begin("Normalizer", "SOURCE_ONE_CONTIGUOUS_SUM33", due)
        lanes = list(values[:8])
        c = self.r["current"]
        c["scratch"] = hexes(lanes)
        for offset in (8, 16, 24):
            for lane in range(8):
                c["output_index"] = lane
                c["inner_index"] = offset + lane
                lanes[lane] = self.op("add", lanes[lane], values[offset + lane])
                c["scratch"][lane] = hx(lanes[lane])
        pairs = []
        for i in (0, 2, 4, 6):
            pairs.append(self.op("add", lanes[i], lanes[i + 1]))
            c["scratch"].append(hx(pairs[-1]))
        left = self.op("add", pairs[0], pairs[1])
        c["scratch"].append(hx(left))
        right = self.op("add", pairs[2], pairs[3])
        c["scratch"].append(hx(right))
        merged = self.op("add", left, right)
        c["scratch"].append(hx(merged))
        tail = self.op("add", merged, values[32])
        c["scratch"].append(hx(tail))
        result = self.op("add", 0.0, tail)
        c["scratch"].append(hx(result))
        self.finish([result])
        return result

    def public(self):
        t, d = self.c, self.d
        self.begin("Public43", "SOURCE_PUBLIC43_AFTER_FILTER", t["tick"])
        values = [self.op("div", float(t["tick"]), 6.0),
                  self.op("div", float(t["budget"]), 3.0),
                  self.op("div", scalar(t["elapsed"]), 9.0),
                  scalar(t["charges"]), float(t["broken"]), float(t["pending"] is not None)]
        if t["pending"] is None:
            values.append(0.0)
        else:
            # Exact bounded integer subtraction precedes the one float divide.
            values.append(self.op("div", float(t["pending"][1] - t["tick"]), 2.0))
        values += [float(t["last_symbol"]), scalar(t["last_reliability"]),
                   scalar(d["latency"]), scalar(d["repair"]), scalar(d["failure"])]
        for i in range(6):
            values += [self.op("div", scalar(d["duration"][i]), 2.0),
                       scalar(d["reliability"][i]), scalar(d["read_price"][i]),
                       self.op("div", float(d["read_delay"][i]), 2.0)]
        values += [float(x) for x in d["drive"]] + [scalar(d["prior_distance"])]
        self.r["public"] = hexes(values)
        self.finish(values)
        return values

    def forecast(self, mass, tick, masks):
        self.begin("MaskForecast", "SOURCE_LEARNED_FULL33_MASK_MATMUL", tick)
        values = []
        c = self.r["current"]
        for j in range(3):
            c["output_index"] = j
            acc = 0.0
            c["accumulator"] = hx(acc)
            for i in range(33):
                c["inner_index"] = i
                product = self.op("mul", mass[i], masks[i][j])
                c["last_product"] = hx(product)
                acc = self.op("add", acc, product)
                c["accumulator"] = hx(acc)
            values.append(acc)
            c["values"].append(hx(acc))
        self.finish(values)
        self.r["forecasts"][str(tick)] = hexes(values)
        return values

    def calculate(self):
        try:
            masks = [[float(x > threshold) for threshold in (-0.5, 0.0, 0.5)]
                     for x in self.coordinates]
            self.r["mask_predicates"] = 99
            self.begin("Prior", "SOURCE_PRIOR_FIRST", 0)
            mass = [0.0] * 33
            # Both controls use the original grid's exact +/-1/8 indices.
            mass[17] = self.op("add", mass[17], 0.5)
            mass[13] = self.op("add", mass[13], 0.5)
            self.finish(mass)
            self.r["phase"] = "SOURCE_HISTORY_INDEX_AFTER_PRIOR"
            history = {h["observation_tick"]: h for h in self.c["history"]}
            if len(history) != len(self.c["history"]):
                raise ReferenceFailure("DUPLICATE_HISTORY")
            self.r["history_index"] = {
                str(h["observation_tick"]): i for i, h in enumerate(self.c["history"])}
            self.r["history_index_complete"] = True
            for tick in range(self.c["tick"]):
                mass = self.transition(mass, tick, False)
                h = history.get(tick + 1)
                if h is not None:
                    selected = self.emission(tick + 1, scalar(h["reliability"]))
                    self.begin("ObservationProduct", "SOURCE_OBSERVATION_INPLACE_PRODUCT", tick + 1)
                    for i in range(33):
                        self.r["current"]["output_index"] = i
                        mass[i] = self.op("mul", mass[i], selected[2 * i + h["value"]])
                        self.r["current"]["values"].append(hx(mass[i]))
                    self.finish(mass)
                    den = self.sum33(mass, tick + 1)
                    self.r["phase"] = "SOURCE_FINITE_POSITIVE_NORMALIZER_ADMISSION"
                    if not den > 0.0:
                        raise ReferenceFailure("IMPOSSIBLE_OBSERVATION_NORMALIZER")
                    self.begin("Normalization", "SOURCE_ONE_VECTOR_DIVISION", tick + 1)
                    for i in range(33):
                        self.r["current"]["output_index"] = i
                        mass[i] = self.op("div", mass[i], den)
                        self.r["current"]["values"].append(hx(mass[i]))
                    self.finish(mass)
            self.begin("FilteredMass", "SOURCE_FILTERED_MASS_RETURN", self.c["tick"])
            self.r["mass"] = hexes(mass)
            self.finish(mass)
            pub = self.public()
            tick = self.c["tick"]
            horizons = [min(tick + 1, 6), min(tick + 2, 6), 6]
            self.r["horizons"] = horizons
            forecasts = {tick: self.forecast(mass, tick, masks)}
            future = list(mass)
            for t in range(tick, 6):
                future = self.transition(future, t, True)
                if t + 1 in horizons:
                    forecasts[t + 1] = self.forecast(future, t + 1, masks)
            self.begin("LearnedBank", "SOURCE_BANK_CONCAT_DUPLICATE_HORIZONS", tick)
            bank = []
            for horizon in horizons:
                bank.extend(forecasts[horizon])
            self.r["bank"] = hexes(bank)
            self.finish(bank)
            self.begin("Assembly", "PREDICT_CONCAT_PUBLIC43_MASS33_BANK9", tick)
            result = pub + mass + bank
            self.r["words"] = hexes(result)
            self.finish(result)
            self.r["complete"] = True
            self.r["phase"] = "RETURNED_ALL85_SOURCE_REFERENCE"
        except BaseException as exc:
            self.r["failed_phase"] = self.r["phase"]
            self.r["phase"] = "FAILED_WITH_RETURNED_PREFIX"
            self.r["error"] = str(exc)
        return self.r


def profile():
    record = {"profile": PROFILE, "implementation": sys.implementation.name,
              "version": list(sys.version_info[:3]), "platform": sys.platform,
              "machine": platform.machine(), "float_info": {
                  "radix": sys.float_info.radix, "mant_dig": sys.float_info.mant_dig,
                  "max_exp": sys.float_info.max_exp, "min_exp": sys.float_info.min_exp,
                  "rounds": sys.float_info.rounds}, "fegetround": None,
              "fegetround_error": None}
    try:
        lib = ctypes.CDLL("libm.so.6")  # Fixed Linux/x86_64 ABI, no alternate library.
        fn = lib.fegetround
        fn.argtypes = []
        fn.restype = ctypes.c_int
        record["fegetround"] = fn()
    except BaseException as exc:
        record["fegetround_error"] = type(exc).__name__
    return record


def admit_profile(p):
    if not (p["implementation"] == "cpython" and p["version"][:2] == [3, 12]
            and p["platform"] == "linux" and p["machine"] == "x86_64"
            and p["float_info"] == {"radix": 2, "mant_dig": 53, "max_exp": 1024,
                                    "min_exp": -1021, "rounds": 1}
            and p["fegetround"] == 0 and p["fegetround_error"] is None):
        raise ReferenceFailure("REFERENCE_PROFILE_REFUSED")


def same(actual, expected, label):
    if actual != expected:
        raise ReferenceFailure(label)


def load_native(path):
    # Called only for the fixed already-closed native output, by its outer owner.
    info = path.lstat()
    if not path.is_file() or path.is_symlink() or info.st_size > FILE_CAP:
        raise ReferenceFailure("NATIVE_RETURN_FILE")
    return json.loads(path.read_bytes())


def dyadic_json(value):
    if not isinstance(value, dict) or value.get("negative") is not False:
        raise ReferenceFailure("EXACT_NONNEGATIVE_SUM")
    limbs = value["limbs_le"]
    n = 0
    for i, limb in enumerate(limbs):
        if type(limb) is not int or not 0 <= limb < 1 << 32:
            raise ReferenceFailure("LIMB")
        n |= limb << (32 * i)
    e = value["exponent"]
    if type(e) is not int or not -4096 <= e <= 4096:
        raise ReferenceFailure("EXPONENT")
    return Fraction(n << e) if e >= 0 else Fraction(n, 1 << -e)


def fee_reference(case, progress):
    """Independent exact sums; six explicitly observed separate latency muls."""
    d = F.definition(case)
    latency = scalar(d["latency"])
    repair = Fraction(d["repair"])
    products = []
    progress.update(phase="FEE_REFERENCE_STARTED", literal_attempted=0, literal_returned=0, latency_words=products)
    total = Fraction(0)
    grid_values = [repair]
    for duration, read in zip(d["duration"], d["read_price"]):
        progress["literal_attempted"] += 1
        product = latency * scalar(duration)
        products.append(hx(product))
        progress["literal_returned"] += 1
        q = Fraction.from_float(product)
        grid_values.extend((q, Fraction(read)))
        total += q + max(Fraction(read), repair)
        progress["partial_sum"] = [str(total.numerator), str(total.denominator)]
    exponent = None
    for q in grid_values:
        if q == 0:
            continue
        n, den = q.numerator, q.denominator
        e = -(den.bit_length() - 1)
        while n & 1 == 0:
            n >>= 1
            e += 1
        exponent = e if exponent is None else min(exponent, e)
    exponent = 0 if exponent is None else exponent
    lattice = Fraction(2) ** (exponent + 53)
    maximum = Fraction.from_float(native(0x7fefffffffffffff))
    sufficient = total <= lattice and total <= maximum
    expected_sum = Fraction(25, 64) if case == F.CASE_NAMES[0] else Fraction(3, 2) + Fraction(4, 1 << 60)
    same(total, expected_sum, "HAND_FEE_SUM")
    progress.update({"sum": [str(total.numerator), str(total.denominator)],
            "lattice": [str(lattice.numerator), str(lattice.denominator)],
            "exponent": exponent, "latency_words": products,
            "reference_float_multiplications": 6,
            "decision": "SufficientForIdenticalEdgeFeeWords" if sufficient else "NotEstablished",
            "scope": "edge_fee_only; not five-word trace or NDU", "phase": "FEE_REFERENCE_RETURNED"})
    return progress


def qualify_case(case, original_files, native_directory, output_directory, budget):
    """Owner callback API; no new native process or reference tree evaluation.

    original_files must be the six already materialized fixture byte strings.
    Native process/descendant reaping is an outer-owner precondition, not inferred
    from any existence of a return file. Every newly computed result is saved
    before comparison. Failure preserves pending result and fixed successful prefix.
    """
    output = Path(output_directory)
    output.mkdir(mode=0o700)  # existing output refuses, no in-function retry
    parent_fd = os.open(output.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)
    counters = {"files": 0, "bytes": 0}
    result = {"case": case, "status": "STARTED", "completed_states": [],
              "reference85_attempted": 0, "reference85_returned": 0, "reference85_qualified": 0,
              "reference_budget_attempted": 0, "reference_budget_returned": 0, "reference_budget_qualified": 0,
              "reference_fee_attempted": 0, "reference_fee_returned": 0, "reference_fee_qualified": 0,
              "current": None, "pending": None, "error": None,
              "selected_slot_capsule_semantics": True,
              "original_table_key_constructor_equivalence": False,
              "numpy_blas_or_private_model_qualification": False}
    def save(name, value):
        raw = value if isinstance(value, bytes) else canonical(value)
        if len(raw) > FILE_CAP or counters["bytes"] + len(raw) > TOTAL_CAP or counters["files"] >= 16:
            raise ReferenceFailure("REFERENCE_RETENTION_CAP")
        with open(output / name, "xb") as f:
            written = f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        if written != len(raw):
            raise ReferenceFailure("REFERENCE_SHORT_WRITE")
        counters["files"] += 1
        counters["bytes"] += len(raw)
    def compare_return(got, expected, success):
        for key in ("complete", "attempted", "returned", "mask_predicates",
                    "emission_predicates", "history_index_complete", "calls",
                    "stages", "mass", "public", "bank", "words"):
            same(got[key], expected[key], "NATIVE_REFERENCE_" + key)
        if not success:
            for key in ("kind", "label", "tick", "output_index", "inner_index",
                        "values", "scratch", "accumulator", "last_product", "complete_words_available"):
                same(got["current"][key], expected["current"][key], "FAILED_CURRENT_" + key)
    try:
        p = profile()
        save("REFERENCE_PROFILE.json", p)
        admit_profile(p)
        same(set(original_files), {"CAPSULE.bin", "ROOT_WORDS.bin", "MODEL_DEFINITION.json",
             "PUBLIC_DEFINITION.json", "INITIAL_CONTROLLER.json", "INPUT_MANIFEST.json"}, "PUBLIC_INPUT_FILES")
        manifest = json.loads(original_files["INPUT_MANIFEST.json"])
        same(manifest["case"], case, "PUBLIC_CASE")
        for name, spec in manifest["files"].items():
            raw = original_files[name]
            same({"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}, spec, "PUBLIC_WHOLE_PIN")
        root = original_files["CAPSULE.bin"]
        same(len(root), F.INITIAL_CAPSULE_BYTES, "ROOT_SIZE")
        native_root = Path(native_directory) / "extras"
        fixed = state_specs(case)
        for name, c, expected_calls in fixed:
            result["current"] = name
            expected_capsule = root[:F.CONTROLLER_OFFSET] + F.controller_bytes(c)
            capsule_path = native_root / name / "CAPSULE.bin"
            if capsule_path.is_symlink() or capsule_path.stat().st_size > 54000:
                raise ReferenceFailure("CAPSULE_FILE")
            same(capsule_path.read_bytes(), expected_capsule, "PREDECLARED_CONTROLLER_FULL_BYTES")
            result["reference85_attempted"] += 1
            result["pending"] = {"phase": "BUILD_REFERENCE_INPUTS"}
            calc = Calculator(case, c, budget)
            expected = calc.calculate()
            result["reference85_returned"] += 1
            result["pending"] = expected
            save(name + ".reference.json", expected)
            same(expected["complete"], True, "REFERENCE_COMPLETE")
            same((expected["attempted"], expected["returned"]), (expected_calls, expected_calls), "REFERENCE_CENSUS")
            got = load_native(native_root / name / "RETURN.json")
            compare_return(got, expected, True)
            result["reference85_qualified"] += 1
            result["completed_states"].append(name)
            result["pending"] = None
            budget()
        if case == F.CASE_NAMES[0]:
            result["current"] = "A_budget_refusal"
            result["reference_budget_attempted"] += 1
            c = fixed[1][1]
            same((native_root / "A_budget_refusal" / "CAPSULE.bin").read_bytes(),
                 root[:F.CONTROLLER_OFFSET] + F.controller_bytes(c), "BUDGET_CONTROLLER")
            expected = Calculator(case, c, budget, operation_limit=953).calculate()
            result["reference_budget_returned"] += 1
            result["pending"] = expected
            save("A_budget_refusal.reference.json", expected)
            same((expected["error"], expected["attempted"], expected["returned"]),
                 ("OperationBudget", 954, 953), "REFERENCE_BUDGET")
            got = load_native(native_root / "A_budget_refusal" / "RETURN.json")
            compare_return(got, expected, False)
            same(got["error"], "RN(OperationBudget)", "NATIVE_BUDGET_TYPE")
            result["reference_budget_qualified"] += 1
            result["pending"] = None
        else:
            result["current"] = "B_homogeneous_refusal"
            same((native_root / "B_homogeneous_refusal" / "HOMOGENEOUS_ROOT.bin").read_bytes(),
                 original_files["ROOT_WORDS.bin"], "ORIGINAL_HOMOGENEOUS_WORDS")
            got = load_native(native_root / "B_homogeneous_refusal" / "RETURN.json")
            same((got["complete"], got["error"], got["attempted"], got["returned"], got["stages"], got["words"]),
                 (False, "HomogeneousTargetIsNotDeploymentBelief", 0, 0, [], None), "HOMOGENEOUS_TYPED_REFUSAL")
            save("B_homogeneous_refusal.reference.json", {
                "raw_root_sha256": hashlib.sha256(original_files["ROOT_WORDS.bin"]).hexdigest(),
                "typed_refusal_checked": True, "reference_float_operations": 0})
        result["current"] = "fee"
        result["reference_fee_attempted"] += 1
        result["pending"] = {}
        expected_fee = fee_reference(case, result["pending"])
        result["reference_fee_returned"] += 1
        result["pending"] = expected_fee
        save("FEE.reference.json", expected_fee)
        got = load_native(native_root / "fee" / "RETURN.json")
        same(got["complete"], True, "FEE_COMPLETE")
        same(got["error"], None, "FEE_ERROR")
        same(got["decision"], expected_fee["decision"], "FEE_DECISION")
        same(got["quantum_exponent"], expected_fee["exponent"], "FEE_GRID")
        same(dyadic_json(got["sum"]), Fraction(*map(int, expected_fee["sum"])), "FEE_SUM")
        same(dyadic_json(got["lattice"]), Fraction(*map(int, expected_fee["lattice"])), "FEE_LATTICE")
        same([got[k] for k in ("outer_attempted", "outer_returned", "rn_attempted", "rn_returned",
                              "nested_exact_attempted", "nested_exact_returned")],
             [36, 36, 6, 6, 18, 18], "FEE_CENSUS")
        result["reference_fee_qualified"] += 1
        result["pending"] = None
        p_after = profile()
        save("REFERENCE_PROFILE_AFTER.json", p_after)
        same(p_after, p, "REFERENCE_PROFILE_STABILITY")
        terminal = load_native(native_root / "EXTRAS_FINAL.json")
        same((terminal["complete"], terminal["error"]), (True, None), "NATIVE_EXTRAS_COMPLETE")
        budget()
        result["status"] = "COMPLETE_PUBLIC_SOURCE_REFERENCE"
    except BaseException as exc:
        result["status"] = "FAILED_WITH_PREFIX"
        result["error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        result["retention_before_final"] = dict(counters)
        save("REFERENCE_FINAL.json", result)
    return result
