"""One decode per pinned failed batch; inspect saved CDF guards, never replay a model."""
import csv
from fractions import Fraction
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import stat
import sys
import traceback

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "diagnosis_v1"
CACHE = HERE.parent / "cache_v1"
CHECKS = []
Q = 1 << 52
STARTS = (4320, 7680, 9280)


def need(ok, name):
    CHECKS.append({"name": name, "passed": bool(ok)})
    if not ok:
        raise ValueError(name)


def identity(path):
    s = path.lstat()
    need(stat.S_ISREG(s.st_mode), "regular:" + path.name)
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}, data


def write_json(path, value):
    with path.open("x", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
        f.write("\n"); f.flush(); os.fsync(f.fileno())


def f64(value):
    x = float(value)
    return {"decimal": x if math.isfinite(x) else None, "hex": x.hex()}


def fraction(value):
    x = Fraction.from_float(float(value))
    return [str(x.numerator), str(x.denominator)]


def exact_difference(upper, lower):
    if not math.isfinite(float(upper)) or not math.isfinite(float(lower)):
        return None
    return str(Fraction.from_float(float(upper))-Fraction.from_float(float(lower)))


def array_id(a, np):
    return {"shape": list(a.shape), "dtype": a.dtype.str,
            "sha256": hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()}


def masks(p, cdf, np):
    lower = np.concatenate((np.zeros_like(cdf[:, :1]), cdf[:, :-1]), axis=1)
    width = cdf - lower
    positive = p > 0
    m = {"cdf_nonfinite": ~np.isfinite(cdf), "last_not_one": cdf[:, -1] != 1,
         "positive_width_not_positive": positive & ~(width > 0),
         "positive_zero_width": positive & (width == 0),
         "positive_negative_width": positive & (width < 0),
         "zero_width_nonzero": (~positive) & (width != 0),
         "legal_probability_zero": (p == 0) & np.array([True, False, True])}
    m["bad_row"] = (m["cdf_nonfinite"].any(axis=1) | m["last_not_one"] |
                    m["positive_width_not_positive"].any(axis=1) | m["zero_width_nonzero"].any(axis=1))
    return lower, width, m


def main():
    need(sys.flags.isolated == 1 and sys.flags.dont_write_bytecode == 1
         and sys.flags.optimize == 0 and __debug__ and sys.byteorder == "little", "launch_flags")
    need(sys._xoptions.get("pycache_prefix") == str(CACHE) and not CACHE.exists(), "fresh_explicit_cache")
    CACHE.mkdir()
    need(not OUT.exists(), "fresh_output")
    OUT.mkdir()
    spec_id, b = identity(HERE / "INPUT_PINS.json")
    spec = json.loads(b)
    self_id, _ = identity(Path(__file__).resolve())
    before, raw = {}, {}
    for role, pin in spec["files"].items():
        ident, data = identity(Path(pin["path"]))
        need(ident == {"bytes": pin["bytes"], "sha256": pin["sha256"]}, "pin:" + role)
        before[role], raw[role] = ident, data
    exe_path = Path(sys.executable).resolve()
    exe_id, _ = identity(exe_path)
    need(exe_id == spec["python_binary"], "python_binary")
    import numpy as np
    need(np.__version__ == "2.3.5" and "torch" not in sys.modules, "numpy_only_runtime")
    np_path = Path(np.__file__).resolve()
    np_id, _ = identity(np_path)
    need(np_id == spec["numpy_entry"], "numpy_entry_identity")
    manifest = json.loads(raw["export/MANIFEST.json"])
    need(manifest["complete"] is True, "original_manifest_complete")
    for role in raw:
        if role.startswith("export/") and role != "export/MANIFEST.json":
            need(before[role] == manifest["members"][role[7:]], "manifest_member:" + role)
    need(raw["export/BEFORE.json"] == raw["export/AFTER.json"], "original_export_before_after_equal")
    run = json.loads(raw["export/RUN_RESULT.json"])
    need(run["complete"] is True and run["mode"] == "export" and run["errors"] == []
         and run["io_errors"] == [] and run["before_after_equal"] is True, "original_export_complete")
    seed = json.loads(raw["export/7103/RESULT.json"])
    need(seed["seed"] == 7103 and seed["complete"] is True and seed["completed_batches"] == 313,
         "original_seed_complete")
    evidence = json.loads(raw["export/7103/BATCH_EVIDENCE.json"])
    need(len(evidence) == 313, "batch_evidence_length")
    failed_starts = [r["start"] for r in evidence if not r["evidence"][1]["q_valid"]]
    need(failed_starts == list(STARTS), "all_original_failed_batches")
    outputs, batch_summaries, bad_nodes, input_rows, mask_rows = {}, [], [], [], []
    calls = 0
    for start in STARTS:
        role = "export/7103/BATCH_" + str(start).zfill(5) + ".npz"
        row = evidence[start // 32]
        file = seed["batch_files"][start // 32]
        need(row["start"] == file["start"] == start and row["stop"] == file["stop"] == start+32
             and file["path"] == role.split("/")[-1], "batch_role:" + str(start))
        need({k: file[k] for k in ("bytes", "sha256")} == before[role], "seed_batch_identity:" + str(start))
        base, edited = row["evidence"]
        need(base["arm"] == "baseline" and base["c"] == 0 and base["q_valid"] is True
             and base["q_failures"] == [] and edited["arm"] == "edited" and edited["c"] == -10
             and edited["q_valid"] is False and edited["exact_q_rows"] == 0, "fixed_arms:" + str(start))
        failure = edited["q_failures"]
        need(len(failure) == 1 and failure[0]["node"] == "edited_actor_1"
             and failure[0]["type"] == "PathFailure"
             and failure[0]["message"] == "Positive CDF interval disappeared", "failure_role:" + str(start))
        key_p, key_c = "edited_actor_1_failure_probability", "edited_actor_1_failure_cdf"
        wanted = ("id", key_p, key_c, "edited_actor_1_probability",
                  "baseline_actor_1_probability", "baseline_actor_1_cdf",
                  "physical_p0_probability", "physical_pt_probability", "edited_actor_0_probability",
                  "physical_p0_counts", "physical_pt_counts", "edited_actor_0_counts")
        with np.load(io.BytesIO(raw[role]), allow_pickle=False) as archive:
            calls += 1
            inventory = tuple(archive.files)
            need(set(wanted).issubset(inventory) and "edited_q_mass" not in inventory
                 and "edited_actor_1_counts" not in inventory and "edited_actor_1_cdf" not in inventory
                 and "baseline_q_mass" in inventory, "npz_roles:" + str(start))
            a = {k: archive[k] for k in wanted}
        ids = a["id"]
        need(ids.dtype == np.dtype("<i8") and np.array_equal(ids, np.arange(2000000+start,2000032+start)),
             "original_input_ids:" + str(start))
        p, cdf = a[key_p], a[key_c]
        need(p.shape == cdf.shape == (3200,3) and p.dtype == cdf.dtype == np.dtype("<f8"),
             "flat_failure_shape:" + str(start))
        for key in (key_p, key_c):
            pin = failure[0]["evidence"][key]
            got = array_id(a[key], np)
            need(got["shape"] == pin["shape"] and got["sha256"] == pin["sha256"],
                 "failure_payload_identity:" + str(start) + ":" + key)
        full = a["edited_actor_1_probability"]
        need(full.shape == (32,10,10,3) and full.dtype == np.dtype("<f8")
             and full.tobytes(order="C") == p.tobytes(order="C"), "C_order_flat_mapping:" + str(start))
        need(bool(np.isfinite(p).all()) and bool(((p >= 0) & (p <= 1)).all()) and
             bool((p[:,1] == 0).all()), "original_probability_values:" + str(start))
        baseline_p, baseline_c = a["baseline_actor_1_probability"], a["baseline_actor_1_cdf"]
        need(baseline_p.shape == baseline_c.shape == (32,10,10,3)
             and baseline_p.dtype == baseline_c.dtype == np.dtype("<f8"), "baseline_shape:" + str(start))
        bp, bc = baseline_p.reshape(3200,3), baseline_c.reshape(3200,3)
        _, _, bm = masks(bp, bc, np)
        need(not bool(bm["bad_row"].any()), "saved_baseline_guard_pass:" + str(start))
        lower, width, m = masks(p, cdf, np)
        for k, shape in (("physical_p0_probability",(32,10)), ("physical_pt_probability",(32,10,10)),
                         ("edited_actor_0_probability",(32,10,3))):
            need(a[k].shape == shape and a[k].dtype == np.dtype("<f8")
                 and bool(np.isfinite(a[k]).all()), "prefix_shape:" + str(start)+":"+k)
        for k in ("physical_p0_counts","physical_pt_counts","edited_actor_0_counts"):
            need(a[k].shape == a[k.replace("_counts","_probability")].shape and
                 a[k].dtype == np.dtype("<i8") and bool((a[k] >= 0).all()) and
                 bool((a[k].sum(axis=-1) == Q).all()), "saved_prefix_counts:" + str(start)+":"+k)
        saved = dict(a)
        saved.update({"derived_"+k:v for k,v in m.items()})
        saved["derived_lower"], saved["derived_width"] = lower, width
        target = OUT / ("BATCH_"+str(start).zfill(5)+".saved_diagnostic_arrays.npz")
        with target.open("xb") as stream:
            np.savez_compressed(stream, **saved); stream.flush(); os.fsync(stream.fileno())
        outputs[target.name] = {k: array_id(v,np) for k,v in saved.items()}
        counts = {k:int(v.sum()) for k,v in m.items()}
        for flat in range(3200):
            local, prefix = divmod(flat,100)
            i,j = divmod(prefix,10)
            mask_rows.append({"batch_start":start,"flat_row":flat,"local_input":local,
                "input_id":int(ids[local]),"initial_token":i,"refined_token":j,"bad":bool(m["bad_row"][flat]),
                **{k:int(v[flat].sum()) if v.ndim == 2 else int(v[flat]) for k,v in m.items() if k!="bad_row"}})
            if not m["bad_row"][flat]:
                continue
            factors = [float(a["physical_p0_probability"][local,i]),
                       float(a["edited_actor_0_probability"][local,i,1]),
                       float(a["physical_pt_probability"][local,i,j])]
            cells = [int(a["physical_p0_counts"][local,i]), int(a["edited_actor_0_counts"][local,i,1]),
                     int(a["physical_pt_counts"][local,i,j])]
            prefix_p = Fraction(1)
            for x in factors:
                prefix_p *= Fraction.from_float(x)
            prefix_n = cells[0]*cells[1]*cells[2]
            bad_actions = [k for k in range(3) if m["positive_width_not_positive"][flat,k]]
            bad_nodes.append({"batch_start":start,"batch_index":start//32,"flat_row":flat,
                "local_input":local,"input_id":int(ids[local]),"initial_token":i,"first_action":1,
                "first_action_name":"T","refined_token":j,"decision":"edited_actor_1 / post-T",
                "action_order":["STOP","T_illegal","I"],"legal_mask":[True,False,True],
                "positive_interval_bad_actions":bad_actions,
                "guard_mask":{k:(v[flat].tolist() if v.ndim==2 else bool(v[flat])) for k,v in m.items()},
                "probability":[f64(x) for x in p[flat]],"cdf":[f64(x) for x in cdf[flat]],
                "lower":[f64(x) for x in lower[flat]],"width":[f64(x) for x in width[flat]],
                "bad_exact_probability_ratios":{str(k):fraction(p[flat,k]) for k in bad_actions},
                "bad_exact_boundary_differences":{str(k):exact_difference(cdf[flat,k],lower[flat,k]) for k in bad_actions},
                "baseline_probability":[f64(x) for x in bp[flat]],"baseline_cdf":[f64(x) for x in bc[flat]],
                "prefix_P_factors":[f64(x) for x in factors],"prefix_P_positive":all(x>0 for x in factors),
                "prefix_P_exact_product":[str(prefix_p.numerator),str(prefix_p.denominator)],
                "prefix_saved_q52_counts":cells,"prefix_saved_q52_positive":all(x>0 for x in cells),
                "prefix_q52_numerator":str(prefix_n),"prefix_q52_denominator":str(Q**3)})
        per_input = m["bad_row"].reshape(32,100).sum(axis=1)
        bad_inputs = []
        for local in range(32):
            n=int(per_input[local])
            input_rows.append({"batch_start":start,"input_id":int(ids[local]),"local_input":local,
                               "bad_categorical_nodes":n,"q_arm_batch_missing":True,
                               "individually_triggering_saved_guard":n>0})
            if n:
                bad_inputs.append(int(ids[local]))
        batch_summaries.append({"batch_start":start,"batch_stop":start+32,"batch_index":start//32,
            "npz_identity":before[role],"mask_counts":counts,"bad_input_ids":bad_inputs,
            "affected_input_count":len(bad_inputs),"batch_missing_input_count":32,
            "nontriggering_but_batch_missing":32-len(bad_inputs),"baseline_bad_nodes":int(bm["bad_row"].sum()),
            "failure_evidence":failure[0],"array_identities":outputs[target.name]})
    need(calls == 3, "exactly_three_npz_decodes")
    for name, rows in (("ALL_NODE_MASKS.csv.gz",mask_rows),("PER_INPUT_SCOPE.csv.gz",input_rows)):
        with (OUT/name).open("xb") as binary:
            with gzip.GzipFile(fileobj=binary,mode="wb",mtime=0) as zipped:
                with io.TextIOWrapper(zipped,encoding="utf-8",newline="") as text:
                    writer=csv.DictWriter(text,fieldnames=list(rows[0]),lineterminator="\n")
                    writer.writeheader();writer.writerows(rows)
    with (OUT/"BAD_NODES.jsonl").open("x",encoding="utf-8") as stream:
        for row in bad_nodes:
            stream.write(json.dumps(row,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n")
        stream.flush();os.fsync(stream.fileno())
    after={}
    for role,pin in spec["files"].items():
        got,_=identity(Path(pin["path"]));need(got==before[role],"after:"+role);after[role]=got
    need(identity(Path(__file__).resolve())[0]==self_id and identity(HERE/"INPUT_PINS.json")[0]==spec_id
         and identity(exe_path)[0]==exe_id and identity(np_path)[0]==np_id,"reader_runtime_after")
    need("torch" not in sys.modules,"no_torch_after")
    need(not any(CACHE.iterdir()), "cache_stayed_empty")
    summary={"schema":"hepta.mnist.q-failure-saved-localization.v1","complete":True,
        "source_publication":spec["source_publication"],"batch_summaries":batch_summaries,
        "bad_nodes":len(bad_nodes),"bad_input_ids":sorted({r["input_id"] for r in bad_nodes}),
        "bad_nodes_P_prefix_positive":sum(r["prefix_P_positive"] for r in bad_nodes),
        "bad_nodes_saved_q_prefix_positive":sum(r["prefix_saved_q52_positive"] for r in bad_nodes),
        "total_categorical_nodes_checked":len(mask_rows),"batch_missing_rows":len(input_rows),
        "npz_decode_calls":calls,"model_forward_calls":0,"leaf_score_calls":0,"compiler_calls":0,"rng_calls":0,
        "checks":len(CHECKS),"runtime":{"python":sys.version,"numpy":np.__version__,"executable":exe_id,"numpy_entry":np_id}}
    write_json(OUT/"SUMMARY.json",summary)
    write_json(OUT/"INPUT_IDENTITIES.json",{"before":before,"after":after,"script":self_id,"pins":spec_id})
    write_json(OUT/"CHECKS.json",CHECKS)
    members={p.name:{"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
             for p in sorted(OUT.iterdir()) if p.is_file()}
    write_json(OUT/"MANIFEST.json",{"complete":True,"members":members})
    print(json.dumps({"complete":True,"bad_nodes":len(bad_nodes),"bad_inputs":len(summary["bad_input_ids"]),
                      "npz_decodes":calls,"checks":len(CHECKS)}))


if __name__ == "__main__":
    try:
        main()
    except BaseException as error:
        if OUT.is_dir():
            try:
                write_json(OUT/"FIRST_FAILURE.json",{"type":type(error).__name__,"message":str(error),
                    "traceback":traceback.format_exc(),"checks":CHECKS})
            except Exception:
                pass
        raise
