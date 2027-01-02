"""Read original bytes and seed schedules only. No model import or RNG call."""
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile

ROOT = Path(__file__).resolve().parent
NAMES = ("prior", "transition", "emission", "readout", "regime_prior", "reset")


def read_sources():
    primary = json.loads((ROOT / "inputs/SOURCE_READBACK.json").read_text())
    extra = json.loads((ROOT / "inputs/ADDITIONAL_READBACK.json").read_text())
    files = {**primary["files"], **extra}
    result = {}
    for key, record in files.items():
        raw = (base64.b64decode(record["content"], validate=False)
               if record["encoding"] == "base64" else record["content"].encode())
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if blob != record["sha"]:
            raise ValueError("original Git blob differs: " + key)
        result[key] = (raw, dict(bytes=len(raw), git_blob=blob,
                                sha256=hashlib.sha256(raw).hexdigest()))
    return result


def npy(raw):
    if raw[:8] != b"\x93NUMPY\x01\x00":
        raise ValueError("only original NPY v1 accepted")
    size = struct.unpack_from("<H", raw, 8)[0]
    h = ast.literal_eval(raw[10:10+size].decode("ascii"))
    if set(h) != {"descr", "shape", "fortran_order"} or h["fortran_order"] is not False:
        raise ValueError("original array header differs")
    return h, raw[10+size:]


def fields(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != {
                x+".npy" for x in (*NAMES, "metadata")}:
            raise ValueError("original NPZ member set or CRC")
        result = {n: npy(archive.read(n+".npy")) for n in NAMES}
        mh, metadata = npy(archive.read("metadata.npy"))
    if mh["descr"] != "|u1" or mh["shape"] != (len(metadata),):
        raise ValueError("metadata shape")
    digest = hashlib.sha256(b"hepta.regime-belief-weights.v1")
    words = []
    for name, (header, value) in result.items():
        if header["descr"] != "<f4":
            raise ValueError("original fields must remain F32 little endian")
        n = 1
        for size in header["shape"]:
            n *= size
        if len(value) != n*4:
            raise ValueError("array length")
        digest.update(name.encode()+str((header["shape"], "<f4")).encode()+value)
        words.extend(struct.unpack("<"+str(n)+"I", value))
    meta = json.loads(metadata)
    if meta["identity"] != digest.hexdigest():
        raise ValueError("original model identity mismatch")
    return result, words, meta


def assignments(source):
    result = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    result[target.id] = node.value
                elif isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple):
                    for name, value in zip(target.elts, node.value.elts):
                        if isinstance(name, ast.Name):
                            result[name.id] = value
    return result


def literal(assignments_map, name):
    return ast.literal_eval(assignments_map[name])


def main():
    originals = read_sources()
    prefix = "research/hcsn_rsi_continuation_20261231/regime_freeze/"
    a = fields(originals[prefix+"regime_rho_1_128.npz"][0])
    b = fields(originals[prefix+"zero_reset_control.npz"][0])
    differing = [i for i, pair in enumerate(zip(a[1], b[1])) if pair[0] != pair[1]]
    if len(a[1]) != 181 or len(b[1]) != 181 or differing != [180]:
        raise ValueError("baseline pair differs outside the original reset word")
    if struct.unpack("<f", a[0]["reset"][1])[0] != 1/128 or b[1][180] != 0:
        raise ValueError("baseline reset pair differs")
    if a[2]["parent"] != b[2]["parent"]:
        raise ValueError("baseline parent differs")
    runtime = hashlib.sha256(originals["regime_model"][0]+originals["numeric_model"][0]).hexdigest()
    if runtime != "f1b54ab0345706c54a24475c4f2d20455d913887754a55edbe886bb1fe174768":
        raise ValueError("two original runtime files differ")

    schedules = []
    def schedule(name, base, groups, pairs, offset=100000):
        schedules.append(dict(name=name, base=base, groups=groups,
                              pairs=pairs, offset=offset))
    for key, name in [("old_regime_protocol", "original_regime_and_replayed_unknown"),
                      ("tools/hcsn/numeric_belief_20261231/qualify.py", "numeric_recovery"),
                      ("tools/hcsn/renewal_belief_evaluation_20261231/protocol.py", "renewal_all_planned_looks"),
                      ("tools/hcsn/posterior_validation_20261230_r4/contract.py", "posterior_r4")]:
        values = assignments(originals[key][0])
        pairs = max(literal(values, "LOOKS")) if "LOOKS" in values else literal(values, "PAIRS")
        schedule(name, literal(values, "SEED_BASE"), len(values["SCENARIOS"].elts), pairs)
    values = assignments(originals["tools/hcsn/task_edit_20261230_r2/tasks.py"][0])
    for name, (base, pairs) in literal(values, "SPLITS").items():
        # Six includes every heldout family and conservatively also the smaller splits.
        schedule("task_edit_"+name, base, 6, pairs)
    dense = json.loads(originals["research/hcsn_rsi_continuation_20261231/ndu_exact/DENSE64_LOOK512_PROTOCOL.json"][0])
    schedule("dyadic_all_planned_looks", dense["seed_base"], len(dense["scenarios"]), max(dense["looks"]))
    values = assignments(originals["prior_contract"][0])
    schedule("previous_fresh_two_families", literal(values, "SEED_BASE"),
             len(literal(values, "FAMILIES")), literal(values, "PAIRS"))
    draft = json.loads(originals["old_draft"][0])
    plan = draft["proposed_sampling"]
    new = [plan["seed_base"] + g*plan["independent_family_seed_offset"]+p
           for g in range(2) for p in range(plan["mirror_pairs_per_family"])]
    if len(new) != 32 or len(set(new)) != 32:
        raise ValueError("new independent seed units differ")
    bootstrap = [202701019990000+i for i in range(2)]
    if set(bootstrap)&set(new) or len(set(bootstrap)) != 2:
        raise ValueError("statistical resampling seed collision")
    for row in schedules:
        old = {row["base"]+g*row["offset"]+p for g in range(row["groups"])
               for p in range(row["pairs"])}
        row.update(unique_seed_ids=len(old), minimum=min(old), maximum=max(old),
                   collisions=sorted((set(new)|set(bootstrap))&old))
        if row["collisions"]:
            raise ValueError("new seeds overlap a previous or reserved historical schedule")
    result = dict(schema="hepta.new-seed.original-input-seed-audit.r2",
                  accepted_readonly=True, candidate_imports=0, rng_calls=0, observations=0,
                  original_runtime_id=runtime, models=[a[2], b[2]],
                  original_F32_words_each=181, changed_word_indices=differing,
                  new_ordered_seed_ids=new, statistical_resampling_seed_ids=bootstrap,
                  previous_schedules=schedules,
                  recovered_readonly_audit=True,
                  earlier_result_sha256="538b9b2e5ce66c02d5a6b910ba005265d76e96814be135638508ddb83278f7d6",
                  earlier_result_not_reconstructed=True,
                  same_seeds_in_unexecuted_old_draft=True,
                  scope="All listed historical belief-panel schedules, including reserved failed/UNKNOWN/max-look ranges; not an assertion about unobserved arbitrary repositories or statistical independence.",
                  source_identities={k:v[1] for k,v in originals.items()})
    raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    path = ROOT/"INPUT_AND_SEED_AUDIT_R2.json"
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        import os
        os.fsync(stream.fileno())
    print(json.dumps(dict(accepted=True, historical_schedules=len(schedules),
                          new_seed_ids=len(new), candidate_imports=0, rng_calls=0,
                          bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()), sort_keys=True))


if __name__ == "__main__":
    main()
