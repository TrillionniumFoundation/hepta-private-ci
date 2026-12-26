"""Saved fit only. Caller owns immutable bytes, time, epoch, I/O and final evidence.

No constructor, encode, task/preference fit, teacher rebuild, calibration or test.
Read callbacks receive only the fixed original names; all full pins are mandatory.
"""
import json
import struct
from english_pair_math import HISTORIES, Q24, Q32, canonical, legal, need, pin
from english_pair_reference import critic_fit, key
from english_critic_conditioned import fit_matrix
from english_critic_certificates import quantization_certificate, teacher_rounding_certificate

FIXED_RECORDS = (
    "FIT_ACQUISITION.json", "FIT_P_STATES.json", "FIT_TEACHER_LEARNED_P.json",
    "FIT_TEACHER_P0.json", "PREFERENCE_Q32.json", "TASK_HEAD_left.json",
    "TASK_HEAD_right.json", "TRAINED_BUNDLE.json", "TRAIN_CRITIC.json", "CRITIC_Q24.json",
    "DATA_MANIFEST.json")
PACKETS = tuple("ENCODE_" + str(i).zfill(4) + "_PACKET.json" for i in range(256))
NAMES = FIXED_RECORDS + ("fit.owner_inputs.jsonl",) + PACKETS


def no_duplicates(pairs):
    result = {}
    for k, value in pairs:
        need(k not in result, "duplicate original JSON key")
        result[k] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def run_saved_fit(np, original_pins, read_original, persist, tick, state, *, final_tick, current_admission):
    """One actual critic fit, same source table and original typed export."""
    need(type(state) is dict and not state, "fresh fixed saved-refit state")
    state.update(schema="hepta.english384.saved-conditioned-critic.v1", complete=False,
        first_error=None, cleanup_errors=[], source_reads_before={}, source_reads_after={},
        fits={}, trained_artifacts={}, actual_encoder_forwards=0,
        task_fits=0, preference_fits=0, critic_fit_attempts=0, critic_fit_returns=0,
        teacher_rebuilds=0, calibration_rows_read=0, test_rows_read=0,
        original_native_or_Cell_executed=False, production_adopted=False)
    try:
        need(type(current_admission) is dict and set(current_admission) ==
             {"source_freeze", "runtime_epoch_before"}, "two explicit current execution pins")
        for name, binding in current_admission.items():
            need(type(binding) is dict and set(binding) == {"bytes", "sha256"}
                 and type(binding["bytes"]) is int and 0 < binding["bytes"] <= 2 << 20
                 and type(binding["sha256"]) is str and len(binding["sha256"]) == 64
                 and binding["sha256"] != "0" * 64
                 and all(c in "0123456789abcdef" for c in binding["sha256"]),
                 "admitted current source/runtime pin:" + name)
        state["current_admission"] = dict(current_admission)
        need(type(original_pins) is dict and set(original_pins) == set(NAMES),
             "all268 exact source pins; no undeclared original member")
        for name, binding in original_pins.items():
            need(type(binding) is dict and set(binding) == {"bytes", "sha256"}
                 and type(binding["bytes"]) is int and 0 < binding["bytes"] <= 1 << 20
                 and type(binding["sha256"]) is str and len(binding["sha256"]) == 64
                 and all(c in "0123456789abcdef" for c in binding["sha256"]),
                 "complete full-byte input pin:" + name)
        need(sum(b["bytes"] for b in original_pins.values()) <= 16 << 20,
             "bounded selected original input bytes")
    except BaseException as exc:
        state["first_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        raise
    primary = None
    def original_receipt(name):
        return dict(original_pins[name], name=name)
    def save(name, value):
        raw = value if type(value) is bytes else canonical(value) + b"\n"
        receipt = persist(name, value)
        need(receipt == dict(pin(raw), name=name), "exact original-shaped output receipt:" + name)
        return receipt
    def read(name, after=False):
        (final_tick if after else tick)()
        need(name in original_pins, "fixed original read name")
        raw = read_original(name, after=after)
        need(type(raw) is bytes and pin(raw) == original_pins[name],
             "original full-byte identity:" + name)
        state["source_reads_after" if after else "source_reads_before"][name] = pin(raw)
        return raw
    try:
        records = {name: decode(read(name)) for name in FIXED_RECORDS}
        rows = [decode(line) for line in read("fit.owner_inputs.jsonl").splitlines()]
        data_manifest = records["DATA_MANIFEST.json"]
        need(len(rows) == 64 and all(row["split"] == "fit" for row in rows)
             and data_manifest["files"]["fit.owner_inputs.jsonl"] == original_pins["fit.owner_inputs.jsonl"],
             "original fit owner rows only; no label/test rendering")
        acquisition = records["FIT_ACQUISITION.json"]
        need(acquisition["complete"] is True and acquisition["rows"] == 64
             and acquisition["forwards"] == 256 and acquisition["source_labels_opened"] is False
             and len(acquisition["packets"]) == 256, "original fit acquisition facts")
        ids = [row["episode_id"] for row in rows]
        need(len(set(ids)) == 64, "unique original fit IDs")
        cache = {episode: [[None, None], [None, None]] for episode in ids}
        for i, (name, item) in enumerate(zip(PACKETS, acquisition["packets"])):
            raw = read(name)
            data = decode(raw)
            row, side, level = i // 4, (i % 4) // 2, i % 2
            need(item == {"episode_id": ids[row], "side": side, "level": level,
                          "packet_pin": original_receipt(name)}, "exact original fit packet order")
            feature = data["feature_q24"]
            need(data["schema"] == "hepta.minilm-text.packet.v1"
                 and type(feature) is list and len(feature) == 384
                 and all(type(q) is int and abs(q) <= Q24 for q in feature),
                 "full384 saved original Q24 feature")
            cache[ids[row]][side][level] = {"feature_q24": feature,
                                           "packet_pin": original_receipt(name)}
        teacher = records["FIT_TEACHER_LEARNED_P.json"]
        prior_teacher = records["FIT_TEACHER_P0.json"]
        states = records["FIT_P_STATES.json"]
        need(set(teacher) == set(prior_teacher) == set(states) == set(ids),
             "same complete64 source support")
        targets = []
        for episode in ids:
            need(set(teacher[episode]) == set(prior_teacher[episode]) == set(states[episode])
                 == {key(h) for h in HISTORIES}, "all five ordered histories retained")
            for history in HISTORIES:
                expected = legal(history)
                value = teacher[episode][key(history)]
                q = value["q"]
                need(value["history"] == list(history) and len(q) == 4
                     and [x is not None for x in q] == expected
                     and q == prior_teacher[episode][key(history)]["q"],
                     "original f0 legal teacher, not newly constructed labels")
                for x in q:
                    need(x is None or (len(x) == 2 and all(type(n) is int for n in x)
                         and x[1] > 0 and abs(x[0]) <= 4*x[1]), "original utility rational range")
                p = states[episode][key(history)]
                need(type(p) is list and len(p) == 2
                     and all(type(v) is int and abs(v) <= Q32 for v in p),
                     "unchanged saved true P states")
                targets.append(q)
        bundle = records["TRAINED_BUNDLE.json"]
        need(bundle["schema"] == "hepta.english-pair.reference-learned-bundle.v1"
             and bundle["immutable_during_calibration_and_test"] is True
             and bundle["teacher_P0"] == original_receipt("FIT_TEACHER_P0.json")
             and bundle["teacher_learned_P"] == original_receipt("FIT_TEACHER_LEARNED_P.json"),
