"""New graph-posterior factorial on fixed old caches, never a Bank83 replay."""
from fractions import Fraction
import gzip
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
import zipfile

FITS = [11, 23, 37, 53, 71]
ARMS = ("KEEP", "FULL", "SIGN", "CONF")


def sha(raw): return hashlib.sha256(raw).hexdigest()


def save(path, value):
    data = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    return dict(bytes=len(data), sha256=sha(data))


def checked(root, pin):
    path = Path(root) / pin["path"]
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 32 << 20:
        raise ValueError("regular bounded input required")
    raw = path.read_bytes()
    if len(raw) != pin["bytes"] or sha(raw) != pin["sha256"]:
        raise ValueError("input bytes changed: " + pin["path"])
    return raw


def decode(raw, dc):
    raw = gzip.decompress(raw)
    if len(raw) > 32 << 20: raise ValueError("decoded original JSON limit")
    def invalid(value): raise ValueError("nonfinite JSON: " + value)
    return json.loads(raw, object_pairs_hook=dc.unique_object, parse_constant=invalid)


def members(original):
    if original["fit_ids"] != FITS or set(original["fits"]) != set(map(str, FITS)):
        raise ValueError("fixed original five parents")
    records = []
    for fit in FITS:
        item = original["fits"][str(fit)]
        if len(item["graphs"]) != 32 or len({r["world_index"] for r in item["graphs"]}) != 32:
            raise ValueError("fixed complete original32")
        records += [item["model"], item["hidden"]] + [r["graph"] for r in item["graphs"]]
    if len(records) != 170 or len({r["path"] for r in records}) != 170:
        raise ValueError("exact170 input membership")
    for pin in records:
        if Path(pin["path"]).is_absolute() or ".." in Path(pin["path"]).parts:
            raise ValueError("relative original input path")
    return records


def ratio(x): return dict(numerator=str(x.numerator), denominator=str(x.denominator))


def contrasts(reports):
    u = {name: Fraction(reports[name]["utility"]) for name in ARMS}
    return {name: ratio(value) for name, value in {
        "sign_at_original_confidence": u["SIGN"] - u["KEEP"],
        "confidence_at_original_sign": u["CONF"] - u["KEEP"],
        "sign_at_oracle_confidence": u["FULL"] - u["CONF"],
        "confidence_at_oracle_sign": u["FULL"] - u["SIGN"],
        "total": u["FULL"] - u["KEEP"],
        "interaction": u["FULL"] - u["SIGN"] - u["CONF"] + u["KEEP"]}.items()}


def summary(records):
    means = {a: sum((Fraction(r["reports"][a]["utility"]) for r in records), Fraction(0)) / len(records) for a in ARMS}
    declines = {}
    for arm in ("FULL", "SIGN", "CONF"):
        delta = [Fraction(r["reports"][arm]["utility"]) - Fraction(r["reports"]["KEEP"]["utility"]) for r in records]
        declines[arm] = dict(negative_worlds=sum(x < 0 for x in delta), worst_delta=ratio(min(delta)),
            mean_delta=ratio(means[arm] - means["KEEP"]))
    return dict(complete_worlds=len(records), exact_means_of_f64_utility_words={a: ratio(v) for a,v in means.items()},
        displayed_means={a: float(v) for a,v in means.items()}, declines_vs_KEEP=declines,
        interaction=ratio(means["FULL"] - means["SIGN"] - means["CONF"] + means["KEEP"]))


def world(graph, h, head, modules, work, prefix, budget):
    np, vg, dc, exact, core = modules
    n = len(graph["states"])
    if h.dtype != np.dtype("<f8") or h.shape != (n, 49) or not np.isfinite(h).all() or np.any(abs(h) > 1) or not np.all(h[:, 48] == 1):
        raise ValueError("original cached tanh48+bias H contract")
    posterior = np.asarray(graph["posterior"], dtype="<f8")
    if posterior.shape != (n,) or not np.isfinite(posterior).all() or np.any((posterior < 0) | (posterior > 1)):
        raise ValueError("stored own-law posterior domain")
    before = dict(vg.WORK); budget(); work["cached_head_calls_attempted"] += 1
    keep, belief, logits = vg.strict_scores(head, h)
    work["cached_head_calls_completed"] += 1
    prefix.update(belief=belief, logits=logits, posterior=posterior)
    full = keep.copy(); full[:, 4], full[:, 5] = 1 - 2 * posterior, 2 * posterior - 1
    saved = {}
    for name, scores in (("KEEP", keep), ("FULL", full)):
        budget(); work["baseline_policy_pairs_attempted"] += 1
        report, detail = vg.evaluate(graph, scores, saved.get("KEEP", {}).get("occupancy"))
        work["baseline_policy_pairs_completed"] += 1
        prefix[name] = dict(report=report, detail=detail)
        saved[name] = dict(report=report, actions=detail["actions"].astype("i1"), occupancy=detail["occupancy"])
    result, _ = core.evaluate(graph, keep, full, saved, vg, exact, work, prefix, budget)
    delta = {k: vg.WORK[k] - before[k] for k in before}
    expected = {k: 0 for k in before}
    expected.update(readout_forward_calls=1, readout_forward_rows=n, complete_policy_DPs=4)
    if delta != expected: raise ArithmeticError("one actual cached-head and four policy pairs required")
    result.update(schema="hepta-new-posterior-factorial-world-v1", historical_score_replay=False,
        terminal_target="original graph.posterior, newly constructed F64 pair",
        full_terminal_words_match_stored_graph=full[:, 4:].tobytes() == np.asarray(graph["terminal"], dtype="<f8")[:, 4:].tobytes(),
        source_work_delta_all_four=delta, exact_contrasts_of_f64_utility_words=contrasts(result["reports"]))
    result.pop("new_heads_hidden_graphs_gradients")
    wrong = keep[:, 4:].argmax(1) != full[:, 4:].argmax(1)
    result["belief_factor_statistics"] = dict(direction_disagreement_states=int(wrong.sum()),
        direction_disagreement_old_reached_states=int((wrong & (saved["KEEP"]["occupancy"] > 0)).sum()),
        confidence_squared_error_full_states=float(np.mean((abs(keep[:, 5]) - abs(full[:, 5])) ** 2)))
    return result


def persist(directory, prefix, result, np):
    arrays = {name: prefix[name] for name in ("belief", "logits", "posterior") if name in prefix}
    for arm in ARMS:
        if arm in prefix:
            arrays.update({arm + "/" + k: v for k, v in prefix[arm]["detail"].items()})
    if arrays:
        with (directory / "ARRAYS.npz").open("xb") as f:
            np.savez_compressed(f, **arrays); f.flush(); os.fsync(f.fileno())
    value = dict(result=result, completed_arms=[x for x in ARMS if x in prefix],
        reports={a: prefix[a]["report"] for a in ARMS if a in prefix},
        certificate=prefix.get("certificate"), arrays={k: dict(shape=list(v.shape), dtype=str(v.dtype),
            sha256=sha(v.tobytes(order="C"))) for k, v in arrays.items()})
    save(directory / "WORLD.json", value)


def main():
    started = time.monotonic(); protocol_path, protocol_sha, input_root, output = sys.argv[1:]
    source = Path(protocol_path).parent; output = Path(output); output.mkdir(exist_ok=False)
    result = dict(schema="hepta-new-posterior-factorial-results-v1", status="FAILED", fits={}, error=None,
        historical_score_replay=False, new_worlds=0, entropy=0, parameter_edits=0)
    work = dict(cached_head_calls_attempted=0, cached_head_calls_completed=0,
        baseline_policy_pairs_attempted=0, baseline_policy_pairs_completed=0)
    vg = None

    def budget():
        if time.process_time() > 110 or time.monotonic() - started > 130:
            raise TimeoutError("new diagnostic cooperative budget")

    def alarm(_sig, _frame): raise TimeoutError("new diagnostic wall alarm")
    signal.signal(signal.SIGALRM, alarm); signal.alarm(135)
    try:
        raw = Path(protocol_path).read_bytes()
        if sha(raw) != protocol_sha: raise ValueError("protocol identity")
        p = json.loads(raw)
        if p["status"] != "FROZEN_FOR_ONE_LOCAL_STUDY": raise ValueError("unfrozen protocol")
        for name, pin in p["source_files"].items(): checked(source, dict(path=name, **pin))
        raw_original = checked(input_root, dict(path="ORIGINAL_PROTOCOL.json", **p["original_protocol"]))
        original = json.loads(raw_original); rows = members(original)
        for pin in rows: budget(); checked(input_root, pin)
        save(output / "INPUTS.json", dict(original_protocol=p["original_protocol"],
            members=[{k: r[k] for k in ("path", "bytes", "sha256")} for r in rows],
            original_order=[dict(fit=fit, worlds=[{k: r[k] for k in ("world_index", "row_start", "row_end", "state_order_sha256")}
                for r in original["fits"][str(fit)]["graphs"]]) for fit in FITS]))
        sys.path.insert(0, str(source / "reference"))
        import numpy as np
        import data_contract as dc
        import value_graph as vg
        import exact_dag_certificate as exact
        import score_decomposition as core
        import fresh_io
        if np.__version__ != "2.3.5" or sys.version_info[:2] != (3, 12) or sys.byteorder != "little":
            raise ValueError("declared new numeric environment")
        if len(os.sched_getaffinity(0)) != 1 or any(os.environ.get(k) != "1" for k in p["threadpool_variables"]):
            raise ValueError("single CPU and four threadpool limits")
        for module in (dc, vg, exact, core, fresh_io):
            if Path(module.__file__).resolve().parent != (source / "reference").resolve():
                raise ValueError("unexpected source import")
        reader = Path(input_root) / "numerical/mxcsr.so"
        numeric = fresh_io.runtime_record(reader, p["numeric_reader_sha256"])
        if len(list(Path("/proc/self/task").iterdir())) != 1:
            raise ValueError("fresh scientific process has unexpected threads")
        save(output / "NUMERIC_BEFORE.json", numeric)
        if {k:v for k,v in numeric.items() if k != "mxcsr_hex"} != p["expected_numeric_capsule"]:
            raise ValueError("predeclared local numeric capsule differs")
        for fit in FITS:
            budget(); spec = original["fits"][str(fit)]; base = decode(checked(input_root, spec["model"]), dc)
            head = dc.head(base)
            if head.shape != (4, 49) or not np.isfinite(head).all(): raise ValueError("fixed head layout")
            raw_h = checked(input_root, spec["hidden"])
            with zipfile.ZipFile(io.BytesIO(raw_h)) as z:
                if z.namelist() != ["H.npy"] or z.getinfo("H.npy").file_size > 32 << 20 or z.testzip() is not None:
                    raise ValueError("original single H array archive")
            with np.load(io.BytesIO(raw_h), allow_pickle=False) as z: hidden = z["H"]
            records = []; result["fits"][str(fit)] = records
            for ordinal, item in enumerate(spec["graphs"]):
                budget(); graph = decode(checked(input_root, item["graph"]), dc)
                keys = [dc.canonical(s) for s in graph["states"]]
                if graph["keys"] != keys or dc.digest(dc.canonical(keys).encode()) != item["state_order_sha256"] or graph["state_order_sha256"] != item["state_order_sha256"]:
                    raise ValueError("exact cached graph state ordering")
                h = hidden[item["row_start"]:item["row_end"]]
                directory = output / (str(fit) + "_" + str(ordinal)); directory.mkdir()
                with (output / "PROGRESS.jsonl").open("ab") as progress:
                    progress.write((json.dumps(dict(fit=fit,ordinal=ordinal,phase="WORLD_STARTED",work=work,source_work=vg.WORK),sort_keys=True)+"\n").encode())
                    progress.flush(); os.fsync(progress.fileno())
                prefix = {}; observed = None
                try:
                    observed = world(graph, h, head, (np, vg, dc, exact, core), work, prefix, budget)
                    observed.update(fit=fit, ordinal=ordinal, world_index=item["world_index"],
                        graph_sha256=item["graph"]["sha256"], hidden_slice_sha256=sha(h.tobytes(order="C")),
                        model_sha256=spec["model"]["sha256"], head_sha256=sha(head.tobytes(order="C")))
                    records.append(observed)
                finally:
                    persist(directory, prefix, observed, np)
        after = fresh_io.runtime_record(reader, p["numeric_reader_sha256"])
        save(output / "NUMERIC_AFTER.json", after)
        if {k: v for k, v in after.items() if k != "mxcsr_hex"} != {k: v for k, v in numeric.items() if k != "mxcsr_hex"}:
            raise ArithmeticError("numeric capsule changed")
        expected = {k: 0 for k in vg.WORK}; expected.update(readout_forward_calls=160,
            readout_forward_rows=72374, complete_policy_DPs=640)
        if vg.WORK != expected or work["exact_graph_validation_calls_completed"] != 160:
            raise ArithmeticError("complete fixed-study work differs")
        for pin in rows: budget(); checked(input_root, pin)
        result["parent_summaries"] = {fit: summary(records) for fit, records in result["fits"].items()}
        result["all_world_summary"] = summary([r for records in result["fits"].values() for r in records])
        result["status"] = "COMPLETE"
    except BaseException:
        result["error"] = traceback.format_exc()
    finally:
        signal.alarm(0)
        result.update(work=work, source_work=dict(vg.WORK) if vg is not None else None,
            process_cpu_seconds=time.process_time(), wall_seconds=time.monotonic() - started,
            cost_scope="same fresh science process including imports, input verification and completed-prefix saves; final save and outer packaging accounted by wait4")
        save(output / "RESULT.json", result)
    return 0 if result["status"] == "COMPLETE" else 1


if __name__ == "__main__": raise SystemExit(main())
