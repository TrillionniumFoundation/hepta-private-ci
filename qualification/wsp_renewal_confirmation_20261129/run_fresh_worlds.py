"""One fresh schedule draw after the complete cohort seal, then original graph/X/H construction."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback
import numpy as np

ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bound(path, digest):
    raw = Path(path).read_bytes()
    if sha(raw) != digest:
        raise ValueError("fixed source or artifact changed: " + str(path))
    return raw


def run(args):
    started, cpu = time.monotonic(), time.process_time()
    p = json.loads((ROOT/"FRESH_EXECUTION_PROTOCOL.json").read_text())
    for name, digest in p["source_sha256"].items():
        bound(ROOT/name, digest)
    design = json.loads(bound(ROOT/"PROTOCOL_DESIGN.json", p["design_sha256"]))
    source = json.loads(bound(ROOT/"SOURCE_CONTRACTS.json", p["source_contracts_sha256"]))
    original = json.loads(bound(args.original_protocol, p["original_protocol_sha256"]))
    if original["public_domains"] != design["new_worlds"]["domains"] or original["state_cap"] != 20000:
        raise ValueError("predeclared public domains or state cap changed")
    if args.cohort_sha != p["cohort_sha256"]:
        raise ValueError("the one completed cohort receipt must be pinned before execution")
    cohort = json.loads(bound(args.cohort, args.cohort_sha))
    if (cohort["cohort_protocol_sha256"] != p["cohort_protocol_sha256"]
            or cohort["head_archive_sha256"] != p["cohort_head_archive_sha256"]
            or cohort["arms"] != p["arms"] or cohort["fits"] != p["fits"]
            or cohort["confirmation_design_sha256"] != p["design_sha256"]):
        raise ValueError("original five-arm cohort required")
    archive = args.cohort.parent/cohort["head_archive_filename"]
    bound(archive, cohort["head_archive_sha256"])
    history = json.loads(bound(args.history_set, p["history_sha256"]))
    if len(history) != 4116 or len(set(history)) != 4116:
        raise ValueError("complete authenticated historical exclusion required")
    for pin in source["required_sources"]:
        bound(args.pinned/pin["path"], pin["sha256"])
    if (np.__version__ != "2.3.5" or len(os.sched_getaffinity(0)) != 1
            or any(os.environ.get(k) != "1" for k in p["single_thread_env"])):
        raise ValueError("fixed numerical environment required")
    sys.path.insert(0, str(args.pinned))
    import study_io as io
    import value_graph as vg
    import data_contract as dc
    from public_sampling import public_world
    from fresh_io import write, runtime_record, sync_ancestors, sync_file
    numeric = runtime_record(args.numeric_control, p["numeric_control"]["sha256"])
    base_by_fit = {}
    for fit in p["fits"]:
        pin = original["fits"][str(fit)]["model"]
        actual = io.checked(args.inputs, pin)
        base = dc.read(actual["path"])
        if sha(np.ascontiguousarray(dc.head(base),dtype="<f8").tobytes()) != cohort["parents"][str(fit)]["parent_head_sha256"]:
            raise ValueError("original parent head identity changed")
        base_by_fit[fit] = base
    sync_file(args.cohort)
    sync_file(archive)
    sync_ancestors(args.cohort.parent)
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    sync_ancestors(args.output)
    identity = args.output.stat().st_dev, args.output.stat().st_ino
    work = dict(entropy_calls=0, public_schedules_attempted=0, public_schedules_completed=0,
                graphs_started=0, graphs_completed=0, worlds_saved=0, authenticated_parent_reads=5)
    records, entropy_written = [], False
    try:
        # The entire cohort and exclusion set are authenticated before the sole draw.
        work["entropy_calls"] += 1
        entropy = os.urandom(32)
        write(args.output/"ENTROPY.json", dict(entropy_hex=entropy.hex(),
            cohort_sha256=args.cohort_sha, history_sha256=p["history_sha256"],
            fresh_protocol_sha256=sha((ROOT/"FRESH_EXECUTION_PROTOCOL.json").read_bytes()), numerical_capsule=numeric))
        entropy_written = True
        used, worlds = set(history), []
        for fit in p["fits"]:
            for domain in ("iid", "ood"):
                seed = int.from_bytes(hashlib.sha256(entropy + dc.canonical(
                    [design["namespace"], args.cohort_sha, fit, domain]).encode()).digest(), "big")
                rng = np.random.Generator(np.random.PCG64(seed))
                for index in range(16):
                    work["public_schedules_attempted"] += 1
                    public = public_world(rng, original["public_domains"][domain],
                        original["public_domains"]["prior_distances"],
                        "wsp_confirm_"+str(fit)+"_"+domain+"_"+str(index))
                    fingerprint = sha(dc.canonical({k: public[k] for k in original["schedule_fields"]}).encode())
                    if fingerprint in used:
                        raise ValueError("schedule collision; entire attempt stops without replacement")
                    used.add(fingerprint)
                    worlds.append(dict(fit=fit, domain=domain, index=index, seed=str(seed),
                        public=public, fingerprint=fingerprint))
                    work["public_schedules_completed"] += 1
        world_path = args.output/"WORLDS_FROZEN.json"
        write(world_path, dict(cohort_sha256=args.cohort_sha, historical_count=len(history), cases=worlds))
        world_sha = sha(world_path.read_bytes())
        # All160 schedule fingerprints are frozen before ANY new graph or model call.
        construction_start = time.process_time()
        def budget():
            if time.process_time()-construction_start > design["new_worlds"]["construction_cpu_ceiling_all_parents"]:
                raise TimeoutError("fixed complete construction CPU ceiling; no world replacement")
        ctx = io.context(original)
        for case in worlds:
            budget()
            fit, domain, index = case["fit"], case["domain"], case["index"]
            directory = args.output/"worlds"/str(fit)/domain/str(index)
            directory.mkdir(mode=0o700, parents=True)
            base = base_by_fit[fit]
            work["graphs_started"] += 1
            built, cost = io.build_items(original, ctx, base,
                [dict(public=case["public"], schedule_sha256=case["fingerprint"])], directory, budget)
            work["graphs_completed"] += 1
            budget()
            item = built[0]
            sync_file(item["graph_pin"]["path"])
            sync_file(item["features_pin"]["path"])
            sync_ancestors(directory)
            row = dict(fit=fit, domain=domain, index=index, fingerprint=case["fingerprint"],
                graph=io.compact_pin(item["graph_pin"]["path"], args.output),
                features=io.compact_pin(item["features_pin"]["path"], args.output),
                state_rows=len(item["H"]), feature_counts=item["feature_counts"], original_build_cost=cost)
            records.append(row)
            write(directory/"BUILD_RECEIPT.json", row)
            work["worlds_saved"] += 1
        budget()
        if len(records) != 160:
            raise ArithmeticError("all scheduled worlds must complete")
        result = dict(schema="hepta-renewal-fresh-construction-v1", status="ALL160_WORLDS_BUILT",
            cohort_sha256=args.cohort_sha, head_archive_sha256=cohort["head_archive_sha256"],
            world_manifest_sha256=world_sha, fresh_protocol_sha256=sha((ROOT/"FRESH_EXECUTION_PROTOCOL.json").read_bytes()),
            records=records, work=work, numerical_capsule=numeric,
            original_work=dict(vg.WORK), arithmetic_audit=dict(ctx.arithmetic_audit),
            construction_cpu_seconds=time.process_time()-construction_start,
            driver_cpu_seconds=time.process_time()-cpu, process_cpu_seconds=time.process_time(),
            pre_run_cpu_seconds=cpu, wall_seconds=time.monotonic()-started,
            candidate_head_forwards=0, gradients=0, production_promotions=0,
            law_scope="Previously unseen schedules under frozen parent OwnTableLaw; not external market outcomes.")
        if (args.output.stat().st_dev, args.output.stat().st_ino) != identity:
            raise RuntimeError("owned construction directory changed")
        write(args.output/"BUILD_SEAL.json", result)
        return result
    except Exception:
        if (args.output.stat().st_dev, args.output.stat().st_ino) == identity:
            try:
                write(args.output/"FAILURE.json", dict(error=traceback.format_exc(), work=work,
                    original_work=dict(vg.WORK), completed_worlds=records, entropy_written=entropy_written,
                    driver_cpu_seconds=time.process_time()-cpu, process_cpu_seconds=time.process_time(),
                    no_retry=True, production_promotions=0))
            except Exception:
                pass
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("inputs", "pinned", "original-protocol", "cohort", "history-set", "numeric-control", "output"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--cohort-sha",required=True)
    run(parser.parse_args())
