"""DRAFT independent framed-wire parser and complete returned-tree comparator.
It does not run a Bellman recursion, native arithmetic, H/head, or source Oracle.
The ordinary owner must first retain the complete original wire and authenticate
the prepared public inputs. Parsing records are inert and confer no authority.
"""
import hashlib
import struct
from dataclasses import dataclass
from fractions import Fraction

MAGIC = b"H33RET1\n"
PROFILE = "hepta33-six-tick-exact-maps-literal-fees-function-tree-draft-v1"
WIRE_CAP = 512 << 20
FRAME_CAP = 8 << 20
METADATA_CAP = 64 << 20
SCALAR_CAP = 100000
ATOM_CAP = 4000000
END = 65535
INDEX_CAP = {1: 0, 2: 0, 3: 0, 4: 0, 5: 5, 6: 5, 7: 11, 8: 6,
             9: 1316, 10: 0, 11: 5, 12: 11, 13: 6, 14: 1316,
             15: 1317, 16: 0, 17: 1316, 18: 0, END: 0}


@dataclass(frozen=True)
class DyadicRecord:
    negative: bool
    exponent: int
    limbs: tuple
    exact: Fraction


def finite_word(word):
    """Decode one finite IEEE word as an exact rational; no host float."""
    if type(word) is not int or not 0 <= word < (1 << 64):
        raise ValueError("WORD_U64")
    sign, exponent, trailing = word >> 63, (word >> 52) & 2047, word & ((1 << 52) - 1)
    if exponent == 2047:
        raise ValueError("WORD_NONFINITE")
    mantissa = trailing if exponent == 0 else trailing | (1 << 52)
    shift = -1074 if exponent == 0 else exponent - 1075
    result = Fraction(mantissa << shift) if shift >= 0 else Fraction(mantissa, 1 << -shift)
    return -result if sign else result


def scalar(value):
    if not isinstance(value, DyadicRecord):
        raise ValueError("EXPECTED_DYADIC_TOKEN")
    return value.exact


def scalars(values):
    if not isinstance(values, list):
        raise ValueError("EXPECTED_DYADIC_LIST")
    return [scalar(x) for x in values]


def short(value):
    """Lossless bounded public comparison output, including IEEE zero words."""
    if isinstance(value, DyadicRecord):
        return {"sign": value.negative, "exponent": value.exponent, "limbs_le": list(value.limbs)}
    if isinstance(value, Fraction):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, bytes):
        return {"bytes": len(value), "sha256": hashlib.sha256(value).hexdigest()}
    if isinstance(value, dict):
        return {str(k): short(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [short(x) for x in value]
    if value is None or type(value) in (int, str, bool):
        return value
    raise TypeError("WIRE_RECORD_SERIALIZATION")


class WireReadback:
    def __init__(self, checkpoint, emit):
        self.checkpoint = checkpoint
        self.emit = emit
        self.frames = {}
        self.prefix = {
            "started": False, "complete": False, "phase": "not_started",
            "offset": 0, "frame_identity": None, "header_hex": None,
            "payload_bytes": 0, "payload_sha256": None, "payload_cursor": 0,
            "current_frame_returned": False, "error": None,
            "work": {"reads_attempted": 0, "reads_returned": 0, "bytes_returned": 0,
                     "frames_attempted": 0, "frames_parsed": 0, "frames_retained": 0,
                     "atoms_attempted": 0, "atoms_parsed": 0,
                     "dyadics_attempted": 0, "dyadics_parsed": 0, "limbs_parsed": 0,
                     "payload_bytes_parsed": 0, "dyadic_bytes": 0},
        }
        self.digest = hashlib.sha256()

    def read(self, handle, count):
        parts = bytearray()
        w = self.prefix["work"]
        while len(parts) < count:
            self.checkpoint("WIRE_READ_BLOCK", short(self.prefix))
            request = min(8192, count - len(parts))
            if w["bytes_returned"] + request > WIRE_CAP:
                raise ValueError("WIRE_CAP")
            w["reads_attempted"] += 1
            raw = handle.read(request)
            w["reads_returned"] += 1
            if not isinstance(raw, bytes) or len(raw) > request:
                raise ValueError("WIRE_READ_TYPE")
            parts.extend(raw)
            self.digest.update(raw)
            w["bytes_returned"] += len(raw)
            self.prefix["offset"] = w["bytes_returned"]
            if not raw:
                raise ValueError("WIRE_TRUNCATED")
        return bytes(parts)

    def parse(self, raw):
        w = self.prefix["work"]
        cursor = 0

        def take(n):
            nonlocal cursor
            end = cursor + n
            if end > len(raw):
                raise ValueError("WIRE_ATOM_TRUNCATED")
            result = raw[cursor:end]
            cursor = end
            self.prefix["payload_cursor"] = cursor
            w["payload_bytes_parsed"] += n
            return result

        def uint(n):
            return int.from_bytes(take(n), "little")

        def atom(depth=0):
            w["atoms_attempted"] += 1
            if w["atoms_attempted"] > ATOM_CAP or depth > 16:
                raise ValueError("WIRE_ATOM_DEPTH_OR_COUNT_CAP")
            if w["atoms_attempted"] % 4096 == 0:
                self.checkpoint("WIRE_ATOM_BLOCK", short(self.prefix))
            start = cursor
            tag = uint(1)
            if tag == 0:
                value = None
            elif tag == 1:
                b = uint(1)
                if b not in (0, 1):
                    raise ValueError("WIRE_BOOLEAN")
                value = bool(b)
            elif tag == 2:
                value = uint(8)
            elif tag == 3:
                value = int.from_bytes(take(8), "little", signed=True)
            elif tag == 4:
                n = uint(4)
                if n > 54000:
                    raise ValueError("WIRE_BYTES_CAP")
                value = take(n)
            elif tag == 5:
                n = uint(2)
                if n > 256:
                    raise ValueError("WIRE_TEXT_CAP")
                value = take(n).decode("utf-8", "strict")
            elif tag == 6:
                w["dyadics_attempted"] += 1
                if w["dyadics_attempted"] > SCALAR_CAP:
                    raise ValueError("WIRE_SCALAR_CAP")
                sign = uint(1)
                exponent = int.from_bytes(take(4), "little", signed=True)
                count = uint(2)
                if sign not in (0, 1) or count > 1024 or abs(exponent) > 32768:
                    raise ValueError("WIRE_DYADIC_DOMAIN")
                limbs = tuple(uint(4) for _ in range(count))
                w["limbs_parsed"] += count
                if not limbs:
                    if sign or exponent:
                        raise ValueError("WIRE_NONCANONICAL_ZERO")
                    exact = Fraction(0)
                else:
                    if not limbs[-1] or not limbs[0] & 1:
                        raise ValueError("WIRE_NONCANONICAL_ODD")
                    magnitude = sum(x << (32 * i) for i, x in enumerate(limbs))
                    exact = (Fraction(magnitude << exponent) if exponent >= 0
                             else Fraction(magnitude, 1 << -exponent))
                    if sign:
                        exact = -exact
                value = DyadicRecord(bool(sign), exponent, limbs, exact)
                w["dyadics_parsed"] += 1
                w["dyadic_bytes"] += cursor - start
            elif tag == 7:
                n = uint(4)
                if n > 1089:
                    raise ValueError("WIRE_LIST_CAP")
                value = [atom(depth + 1) for _ in range(n)]
            elif tag == 8:
                n = uint(2)
                if n > 64:
                    raise ValueError("WIRE_MAP_CAP")
                value = {}
                for _ in range(n):
                    key = atom(depth + 1)
                    if type(key) is not str or key in value:
                        raise ValueError("WIRE_MAP_KEY")
                    value[key] = atom(depth + 1)
            else:
                raise ValueError("WIRE_ATOM_TAG")
            w["atoms_parsed"] += 1
            return value

        value = atom()
        if cursor != len(raw):
            raise ValueError("WIRE_PAYLOAD_TRAILING")
        if w["payload_bytes_parsed"] - w["dyadic_bytes"] > METADATA_CAP:
            raise ValueError("WIRE_METADATA_CAP")
        return value

    def run(self, handle):
        if self.prefix["started"]:
            raise RuntimeError("WIRE_READBACK_REENTRY")
        self.prefix["started"] = True
        w = self.prefix["work"]
        previous = (0, -1)
        try:
            self.prefix["phase"] = "magic"
            if self.read(handle, 8) != MAGIC:
                raise ValueError("WIRE_MAGIC")
            while True:
                before = (w["frames_parsed"], w["bytes_returned"],
                          w["dyadics_parsed"], w["limbs_parsed"])
                w["frames_attempted"] += 1
                if w["frames_attempted"] > 8192:
                    raise ValueError("WIRE_FRAME_COUNT")
                self.prefix["phase"] = "header"
                header = self.read(handle, 12)
                self.prefix["header_hex"] = header.hex()
                kind, reserved, index, length = struct.unpack("<HHII", header)
                self.prefix["frame_identity"] = [kind, index]
                self.prefix["current_frame_returned"] = False
                if (reserved or kind not in INDEX_CAP or index > INDEX_CAP[kind]
                        or (kind, index) <= previous or length > FRAME_CAP
                        or (previous[0] == 0 and kind != 1)):
                    raise ValueError("WIRE_FRAME_IDENTITY")
                self.prefix["phase"] = "payload"
                raw = self.read(handle, length)
                self.prefix["payload_bytes"] = len(raw)
                self.prefix["payload_sha256"] = hashlib.sha256(raw).hexdigest()
                self.prefix["payload_cursor"] = 0
                # The complete original wire is already retained by the native
                # phase; this event pins the exact slice BEFORE decoding it.
                self.emit("wire_frame_bytes", {
                    "kind": kind, "index": index, "offset": before[1],
                    "header_hex": header.hex(), "payload_bytes": len(raw),
                    "payload_sha256": self.prefix["payload_sha256"],
                })
                self.prefix["phase"] = "parse"
                value = self.parse(raw)
                self.frames[(kind, index)] = value
                self.prefix["current_frame_returned"] = True
                w["frames_parsed"] += 1
                if kind == END:
                    if previous[0] != 18 or not all(
                            (k, 0) in self.frames for k in (1, 2, 3, 4, 10, 16, 18)):
                        raise ValueError("WIRE_REQUIRED_FRAMES")
                    actual = tuple(value.get(k) for k in (
                        "frames_before_end", "wire_bytes_before_end",
                        "dyadics_before_end", "limbs_before_end"))
                    if actual != before:
                        raise ValueError("WIRE_FOOTER_CENSUS")
                    self.prefix["phase"] = "eof"
                    w["reads_attempted"] += 1
                    extra = handle.read(1)
                    w["reads_returned"] += 1
                    self.digest.update(extra)
                    w["bytes_returned"] += len(extra)
                    if extra:
                        raise ValueError("WIRE_TRAILING_BYTES")
                self.emit("wire_frame_parsed", {
                    "kind": kind, "index": index,
                    "work": dict(w), "semantic_authority": False,
                })
                w["frames_retained"] += 1
                previous = (kind, index)
                if kind == END:
                    break
            result = {"bytes": w["bytes_returned"], "sha256": self.digest.hexdigest(),
                      "work": dict(w), "semantic_authority": False}
            self.emit("wire_grammar_returned", result)
            self.checkpoint("WIRE_GRAMMAR_AFTER_RETENTION", result)
            self.prefix["complete"] = True
            self.prefix["phase"] = "inert_frames_returned"
            return self.frames, result
        except BaseException as error:
            self.prefix["error"] = {"type": type(error).__name__, "message": str(error)}
            raise


def outcome(value):
    if value == [0]:
        return "NoDue"
    if value == [1]:
        return "Failure"
    if value == [2, 0]:
        return "Success0"
    if value == [2, 1]:
        return "Success1"
    raise ValueError("WIRE_OUTCOME")


def controller_values(c):
    expected = {"tick", "budget", "broken", "pending", "last_symbol",
                "last_reliability_word", "elapsed_word", "charges_word",
                "terminal", "submitted", "history"}
    if set(c) != expected:
        raise ValueError("WIRE_CONTROLLER_KEYS")
    return {
        "tick": c["tick"], "budget": c["budget"], "broken": c["broken"],
        "pending": None if c["pending"] is None else tuple(c["pending"]),
        "last_symbol": c["last_symbol"],
        "last_reliability": finite_word(c["last_reliability_word"]),
        "elapsed": finite_word(c["elapsed_word"]), "charges": finite_word(c["charges_word"]),
        "terminal": c["terminal"], "submitted": c["submitted"],
        "history": [{"source_tick": h["source_tick"], "observation_tick": h["observation_tick"],
                     "value": h["value"], "reliability": finite_word(h["reliability_word"])}
                    for h in c["history"]],
    }


class CompleteComparison:
    """Candidate paths are only compared after the independent run is complete."""
    def __init__(self, emit, checkpoint):
        self.emit, self.checkpoint = emit, checkpoint
        self.prefix = {"started": False, "complete": False, "current": None,
                       "checks_attempted": 0, "checks_retained": 0,
                       "node_checks_completed": 0, "branch_checks_completed": 0,
                       "legal_q_values_compared": 0, "error": None}

    def equal(self, label, actual, expected):
        p = self.prefix
        p["checks_attempted"] += 1
        matched = actual == expected
        p["current"] = {"label": label, "actual": short(actual), "expected": short(expected),
                        "matched": matched, "index": p["checks_attempted"]}
        self.emit("wire_comparison", p["current"])
        p["checks_retained"] += 1
        if not matched:
            raise ValueError("WIRE_REFERENCE_MISMATCH:" + label)
        if p["checks_attempted"] % 64 == 0:
            self.checkpoint("WIRE_COMPARE_BLOCK", dict(p))

    def flag_false(self, value, keys, context):
        for key in keys:
            self.equal(context + "." + key, value[key], False)

    def run(self, frames, reference, reference_result, capsule, root_words, source_pins):
        if self.prefix["started"]:
            raise RuntimeError("WIRE_COMPARISON_REENTRY")
        self.prefix["started"] = True
        try:
            if not reference["complete"] or not reference["nodes"]:
                raise ValueError("INDEPENDENT_REFERENCE_NOT_COMPLETE")
            inputs, work, compile_meta, law = (frames[(k, 0)] for k in (1, 2, 3, 4))
            program, evaluation_meta, returned = (frames[(k, 0)] for k in (10, 16, 18))
            self.equal("input.profile", inputs["profile"], PROFILE)
            self.equal("input.capsule_original", inputs["capsule_original_bytes"], capsule)
            self.equal("input.root_words", inputs["root_chart_original_words"],
                       {"mass_words": root_words[:33], "b_word": root_words[33]})
            self.flag_false(inputs, ("scientific_authority", "external_input_authentication",
                                    "durability_or_tree_cleanup"), "input")
            for name in ("compile_prefix_present", "program_present",
                         "evaluation_prefix_present", "evaluation_present",
                         "whole_byte_hash_required_from_owner"):
                self.equal("input." + name, inputs[name], True)
            self.flag_false(program, ("source_or_f64_or_quality_authority",), "program")
            self.flag_false(returned, ("source_or_f64_or_quality_authority",), "return")
            self.flag_false(frames[(END, 0)], (
                "science_complete_or_accepted", "fsync_or_external_whole_hash_complete"), "footer")
            self.equal("footer.snapshot_wire_complete", frames[(END, 0)]["snapshot_wire_complete"], True)
            self.equal("program.sources", program["sources"], source_pins)
            self.equal("return.sources", returned["sources"], source_pins)
            for name, obj in (("compile", compile_meta), ("law", law), ("evaluation", evaluation_meta)):
                self.equal(name + ".complete", obj["complete"], True)
                if "error" in obj:
                    self.equal(name + ".error", obj["error"], None)
            nodes = reference["nodes"]
            n = len(nodes)
            expected_counts = {
                "compile_calls_attempted": 1, "compile_calls_completed": 1,
                "nodes_attempted": n, "nodes_returned": n,
                "continuations_attempted": sum(len(x["continuations"]) for x in nodes),
                "continuations_returned": sum(len(x["continuations"]) for x in nodes),
                "edges_attempted": n - 1, "edges_returned": n - 1,
                "evaluation_calls_attempted": 1, "evaluation_calls_completed": 1,
                "activations_attempted": n, "activations_returned": n,
                "branch_evaluations_attempted": n - 1, "branch_evaluations_returned": n - 1,
            }
            self.equal("tree.complete_counts", work["tree_counts"], expected_counts)
            for name in ("exact",):
                self.equal(name + ".returned", work[name]["operations_attempted"],
                           work[name]["operations_returned"])
            self.equal("literal.returned", work["literal_fee"]["attempted"], work["literal_fee"]["returned"])
            expected_literal = sum(4 if c["action"] == 1 else 5
                                   for node in nodes for c in node["continuations"])
            self.equal("literal.independent_operation_census",
                       work["literal_fee"]["attempted"], expected_literal)
            self.equal("literal.full_tree_bound", work["literal_fee"]["attempted"] <= 5550, True)
            self.equal("wide.full_tree_bound", work["exact"]["operations_attempted"] <= 1415446, True)
            self.equal("compile.nodes", compile_meta["nodes"], n)
            self.equal("program.nodes", program["nodes"], n)
            self.equal("evaluation.activations", evaluation_meta["activations"], n)
            for kind in (9, 14, 17):
                self.equal("frame_indices." + str(kind),
                           sorted(i for k, i in frames if k == kind), list(range(n)))
            for first, second, count in ((5, 11, 6), (7, 12, 12), (8, 13, 7)):
                self.equal("book.indices." + str(first),
                           sorted(i for k, i in frames if k == first), list(range(count)))
                self.equal("book.indices." + str(second),
                           sorted(i for k, i in frames if k == second), list(range(count)))
                for i in range(count):
                    self.equal("book.retained_copy." + str(first) + "." + str(i),
                               frames[(first, i)], frames[(second, i)])
            chart_ids = sorted(i for k, i in frames if k == 15)
            self.equal("chart.contiguous", chart_ids, list(range(len(chart_ids))))
            self.equal("chart.count", evaluation_meta["chart_pool"], len(chart_ids))
            expected_chart = nodes[0]["mass"] + [nodes[0]["b"]]
            self.equal("evaluation.root_decoded", scalars(evaluation_meta["root_words_decoded"]), expected_chart)
            reference_paths = {tuple(x["path"]): x for x in nodes}
            self.equal("reference.unique_paths", len(reference_paths), n)
            # Derive paths solely to establish a bijection; no candidate field
            # is used to generate or modify the independent reference.
            paths, stack = {}, [(0, ())]
            while stack:
                index, path = stack.pop()
                if index in paths or (14, index) not in frames:
                    raise ValueError("WIRE_TREE_CYCLE_OR_INDEX")
                paths[index] = path
                pnode = frames[(14, index)]
                for cont in reversed(pnode["continuations"]):
                    for edge in reversed(cont["branches"]):
                        child = edge["child"]
                        if type(child) is not int or child <= index or child >= n:
                            raise ValueError("WIRE_TREE_CHILD_ORDER")
                        stack.append((child, path + ((cont["action"], outcome(edge["outcome"])),)))
                if len(paths) > n:
                    raise ValueError("WIRE_TREE_NODE_CAP")
            self.equal("path.complete_bijection", sorted(paths.values()), sorted(reference_paths))
            for index in range(n):
                path = paths[index]
                ref = reference_paths[path]
                pnode = frames[(14, index)]
                self.equal("node.copy." + str(index), frames[(9, index)], pnode)
                self.equal("node.index." + str(index), pnode["index"], index)
                self.equal("node.reference_preorder." + str(index), ref["index"], index)
                self.equal("node.complete." + str(index), pnode["complete"], True)
                expected_controller = {k: v for k, v in ref["controller"].items() if k != "fee_state"}
                self.equal("controller." + str(index), controller_values(pnode["controller"]), expected_controller)
                # Zero-valued public controller fields are positive-zero words.
                for name in ("last_reliability_word", "elapsed_word", "charges_word"):
                    if finite_word(pnode["controller"][name]) == 0:
                        self.equal("controller.positive_zero." + str(index) + "." + name,
                                   pnode["controller"][name], 0)
                self.equal("legal." + str(index), pnode["legal"], ref["legal"])
                self.equal("continuation.count." + str(index),
                           len(pnode["continuations"]), len(ref["continuations"]))
                activation = frames[(17, index)]
                self.equal("activation.node." + str(index), activation["node"], index)
                self.equal("activation.complete." + str(index), activation["complete"], True)
                self.equal("activation.chart." + str(index),
                           scalars(frames[(15, activation["chart_id"])]), ref["mass"] + [ref["b"]])
                self.equal("activation.advanced." + str(index),
                           scalars(activation["advanced_mass"]), [] if ref["advanced"] is None else ref["advanced"])
                self.equal("activation.positive." + str(index),
                           scalar(activation["terminal_positive_mass"]), ref["positive_mass"])
                self.equal("activation.twice_positive." + str(index),
                           scalar(activation["terminal_twice_positive"]), 2 * ref["positive_mass"])
                actual_q = [None if q is None else scalar(q) for q in activation["action_values"]]
                self.equal("activation.all_q." + str(index), actual_q, ref["q"])
                self.prefix["legal_q_values_compared"] += sum(ref["legal"])
                self.equal("activation.lowest_id_winner." + str(index), activation["selected_action"], ref["selected"])
                self.equal("activation.value." + str(index), scalar(activation["value"]), ref["value"])
                flat_branches = []
                for ordinal, (pc, rc) in enumerate(zip(pnode["continuations"], ref["continuations"])):
                    label = str(index) + "." + str(ordinal)
                    self.equal("continuation.action." + label, pc["action"], rc["action"])
                    self.equal("continuation.complete." + label, pc["complete"], True)
                    recipe = pc["source_recipe"]
                    decoded_recipe = {
                        "old_charges": finite_word(recipe["old_charges_word"]),
                        "old_elapsed": finite_word(recipe["old_elapsed_word"]),
                        "extra": None if recipe["extra_fee_word"] is None else finite_word(recipe["extra_fee_word"]),
                        "latency": finite_word(recipe["latency_word"]),
                        "duration": finite_word(recipe["duration_word"]),
                    }
                    self.equal("fee.recipe." + label, decoded_recipe, rc["fee"]["recipe"])
                    self.equal("fee.trace." + label,
                               [finite_word(v) for v in pc["literal_fee_trace"]], rc["fee"]["trace"])
                    self.equal("fee.word_duplicate." + label,
                               pc["literal_edge_fee_word"], pc["literal_fee_trace"][4])
                    self.equal("fee.exact." + label, scalar(pc["exact_edge_fee"]), rc["fee"]["trace"][4])
                    for j, word in enumerate(pc["literal_fee_trace"]):
                        if finite_word(word) == 0:
                            self.equal("fee.positive_zero." + label + "." + str(j), word, 0)
                    self.equal("branch.count." + label, len(pc["branches"]), len(rc["branches"]))
                    for branch_index, (pe, re) in enumerate(zip(pc["branches"], rc["branches"])):
                        el = label + "." + str(branch_index)
                        self.equal("edge.outcome." + el, outcome(pe["outcome"]), re["outcome"])
                        self.equal("edge.child." + el, pe["child"], re["child"])
                        self.equal("edge.attempted." + el, pe["child_attempted_index"], re["child"])
                        flat_branches.append((pc["action"], branch_index, re))
                self.equal("evaluation_branch.count." + str(index),
                           len(activation["branches"]), len(flat_branches))
                for j, (actual, (action, ordinal, refbranch)) in enumerate(zip(activation["branches"], flat_branches)):
                    label = str(index) + "." + str(j)
                    self.equal("evaluation_branch.identity." + label,
                               [actual["action"], actual["ordinal"], outcome(actual["outcome"]), actual["child_node"]],
                               [action, ordinal, refbranch["outcome"], refbranch["child"]])
                    for field in ("child_activation_attempted_index", "child_activation"):
                        self.equal("evaluation_branch." + field + "." + label, actual[field], refbranch["child"])
                    self.equal("evaluation_branch.chart." + label,
                               scalars(frames[(15, actual["child_chart_id"])]),
                               refbranch["mass"] + [refbranch["b"]])
                    for actual_name, ref_name in (
                            ("child_value", "child_value"), ("fee_times_child_b", "fee_times_b"),
                            ("charged_value", "charged"), ("cumulative_action_value", "cumulative")):
                        self.equal("evaluation_branch." + actual_name + "." + label,
                                   scalar(actual[actual_name]), refbranch[ref_name])
                    self.equal("evaluation_branch.complete." + label, actual["complete"], True)
                    self.prefix["branch_checks_completed"] += 1
                self.prefix["node_checks_completed"] += 1
                self.checkpoint("WIRE_NODE_ALL_VALUES_COMPARED", dict(self.prefix))
            witnesses = {"grid_case": reference["case"] == "grid_complete_33",
                         "weighted_case": reference["case"] == "nongrid_weighted_alias_complete"}
            if witnesses["weighted_case"]:
                zero_path = ((2, "Success0"), (2, "NoDue"), (1, "Success0"))
                zero_node = reference_paths[zero_path]
                self.equal("weighted.zero_chart.mass", zero_node["mass"], [Fraction(0)] * 33)
                self.equal("weighted.zero_chart.b", zero_node["b"], Fraction(0))
                self.equal("weighted.zero_chart.all_legal_q", [
                    q for q, allowed in zip(zero_node["q"], zero_node["legal"]) if allowed],
                    [Fraction(0)] * sum(zero_node["legal"]))
                self.equal("weighted.zero_chart.lowest_id", zero_node["selected"], 0)
                alias_node = reference_paths[((2, "Success0"),)]
                alias_read = next(c for c in alias_node["continuations"] if c["action"] == 2)
                self.equal("weighted.full_prefix_read_fee", alias_read["fee"]["trace"][4], Fraction(0))
                self.equal("weighted.positive_source_read_extra",
                           alias_read["fee"]["recipe"]["extra"], Fraction(1, 1 << 60))
                wait_node = reference_paths[((1, "NoDue"),)]
                self.equal("weighted.independent_b", wait_node["b"], Fraction(1))
                self.equal("weighted.unnormalized_mass",
                           sum(wait_node["mass"], Fraction(0)), Fraction(3, 4) - Fraction(1, 1 << 41))
                root_read = next(c for c in nodes[0]["continuations"] if c["action"] == 2)
                self.equal("weighted.branch_b_sum",
                           sum((b["b"] for b in root_read["branches"]), Fraction(0)),
                           Fraction(13, 16) - Fraction(3, 1 << 43))
                witnesses.update({"zero_chart_not_pruned": True,
                                  "full_prefix_fee_differs_from_zero_prefix_extra": True,
                                  "mass_and_b_not_identified": True,
                                  "branch_weights_not_forced_to_one": True})
            self.equal("return.initial_q",
                       [None if q is None else scalar(q) for q in returned["initial_action_values"]],
                       reference_result["initial_q"])
            self.equal("return.initial_action", returned["initial_action"], reference_result["initial_action"])
            self.equal("return.initial_value", scalar(returned["initial_value"]), reference_result["initial_value"])
            result = {"nodes": n, "branches": n - 1,
                      "legal_q_values_compared": self.prefix["legal_q_values_compared"],
                      "checks_attempted": self.prefix["checks_attempted"],
                      "checks_retained": self.prefix["checks_retained"],
                      "all_complete_path_values_equal": True, "declared_witnesses": witnesses,
                      "original_f64_or_hepta_checkpoint_or_quality_authority": False}
            self.emit("wire_complete_comparison_returned", result)
            self.checkpoint("WIRE_COMPARE_AFTER_RETURN_RETENTION", result)
            self.prefix["complete"] = True
            return result
        except BaseException as error:
            self.prefix["error"] = {"type": type(error).__name__, "message": str(error)}
            raise
