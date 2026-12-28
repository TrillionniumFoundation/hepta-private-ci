"""Evaluate externally sealed candidates once; default mode only checks hashes.

No optimizer is imported. The new64 source is tokenized only inside execute().
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import re
import resource
import signal
import sys
import time
import traceback
import types

HERE = Path(__file__).resolve().parent
SOURCE_FILES = {"run_actual.py", "admission.py", "evidence.py", "runtime.py",
                "FRESH64_DATA_PROTOCOL.json", "RUNTIME_PROFILE.json"}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def public_projection(value, aliases):
    """Keep every outcome/error while replacing private filesystem locations."""
    def text(item):
        for original, label in sorted(aliases.items(), key=lambda pair: -len(pair[0])):
            item = item.replace(original, label)
        return re.sub(r'''(?<![\w:/])/(?:[^\s"'<>]+)''',
                      lambda found: "<private-path>/"+found.group(0).rsplit("/", 1)[-1], item)
    if isinstance(value, dict):
        return {text(str(k)): public_projection(v, aliases) for k, v in value.items()}
    if isinstance(value, list):
        return [public_projection(v, aliases) for v in value]
    return text(value) if isinstance(value, str) else value


def load_bound(name, manifest):
    path = HERE/(name+".py")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest["source_files"][path.name]:
        raise ValueError("bound source changed before import: " + path.name)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, str(path), "exec"), module.__dict__)
    return module


def bootstrap(args):
    if digest(args.manifest) != args.expected_manifest_sha256:
        raise ValueError("external sealed-manifest SHA differs")
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate manifest member: " + key)
            result[key] = value
        return result
    manifest = json.loads(args.manifest.read_text(), object_pairs_hook=unique)
    if set(manifest.get("source_files", {})) != SOURCE_FILES:
        raise ValueError("complete exact source binding required")
    bound = {args.manifest: args.expected_manifest_sha256}
    for name, sha in manifest["source_files"].items():
        if digest(HERE/name) != sha:
            raise ValueError("source hash differs: " + name)
        bound[HERE/name] = sha
    admission = load_bound("admission", manifest)
    data, profile, paths, other = admission.preflight(HERE, args.manifest, args.model, manifest)
    bound.update(other)
    return manifest, admission, data, profile, paths, bound


def parent_cache_check(parent, cache, writable, evidence):
    import numpy as np
    checks = {}
    for name in ("teacher", "protection", "calibration", "transfer"):
        hidden, logits = parent[name]
        stats, _ = evidence.parent_statistics(hidden, logits, cache[name+"_labels"], writable)
        record = checks[name] = dict(
            hidden_words_equal=evidence.exact_words(hidden, cache[name+"_hidden"]),
            selected_logit_words_equal=evidence.exact_words(logits[:, writable], cache[name+"_writable_logits"]),
            label_logit_words_equal=evidence.exact_words(stats["label_logits"], cache[name+"_label_logit"]),
            max_partition_difference=float(np.max(np.abs(stats["log_partition"]-cache[name+"_log_partition"]))),
            max_frozen_logmass_difference=float(np.max(np.abs(stats["frozen_logmass"]-cache[name+"_frozen_logsumexp"]))))
        record["passed"] = bool(record["hidden_words_equal"] and record["selected_logit_words_equal"]
            and record["label_logit_words_equal"] and record["max_partition_difference"] <= 2e-13
            and record["max_frozen_logmass_difference"] <= 2e-13)
    return checks


def evaluate_arm(runtime, snapshot, head, readonly, cache, update, parent, contexts, labels,
                 manifest, arm, output, budget, evidence, helpers):
    import numpy as np
    start, cpu, before = time.monotonic(), time.process_time(), runtime.counter.copy()
    writable, prompt, targets = cache["writable"], cache["prompt"], cache["targets"]
    gates, phases = manifest["scientific_gates"], arm["phases"]
    arrays, observed = {"update": update.copy(), "parent_rows": head[writable].copy(), "writable": writable.copy()}, {}
    expected, fatal, evidence_failure = None, None, None
    arm["started"] = True
    try:
        if runtime.state_digest() != manifest["parent_state_sha256"]:
            raise ValueError("parent state differs before arm")
        helpers.verify_head(runtime, head)
        with evidence.phase(phases, "installation", runtime):
            installed, expected, effective = helpers.installation_arrays(head, writable, update)
            arrays.update(installed_rows=installed, effective_update=effective)
            arm["installation_started"] = True
            with runtime.torch.no_grad():
                runtime.model.embed_out.weight.index_copy_(0, runtime.torch.from_numpy(writable.copy()),
                                                          runtime.torch.from_numpy(installed))
            arm["installed_head_sha256"] = helpers.verify_head(runtime, expected)
            if runtime.state_digest(exclude_head=True) != readonly:
                raise ValueError("non-head state changed during installation")
            arm.update(ideal_energy=float(np.sum(update**2)/2), effective_energy=float(np.sum(effective**2)/2),
                       F32_installation_error=float(np.linalg.norm(effective-update)))
        with evidence.phase(phases, "teacher", runtime):
            observed["teacher"] = runtime.teacher(prompt, targets)
        with evidence.phase(phases, "greedy", runtime):
            arm["greedy"] = runtime.greedy(prompt, targets, 0)
        for name in ("protection", "calibration", "transfer", "fresh64"):
            with evidence.phase(phases, name, runtime):
                observed[name] = runtime.panel(contexts[name])
        with evidence.phase(phases, "full_vocabulary_metrics", runtime):
            arm["metrics"], arm["feature_identity"], arm["encoding"], arm["cached_predictions"] = {}, {}, {}, {}
            for name, (hidden, logits) in observed.items():
                arm["metrics"][name] = evidence.panel_metrics(parent[name][1], logits, labels[name])
                arm["feature_identity"][name] = evidence.exact_words(parent[name][0], hidden)
                encoded, arm["encoding"][name] = evidence.compact_actual(parent[name][1], logits, writable)
                arrays.update({name+"_"+k: v for k, v in encoded.items()})
                if not arm["feature_identity"][name]:
                    arrays[name+"_changed_hidden"] = hidden
                if name != "fresh64":
                    arm["cached_predictions"][name] = evidence.cache_prediction(
                        cache, name, effective, logits, parent[name][1], writable)
            old96 = np.vstack([parent[n][1] for n in ("calibration", "transfer")])
            new96 = np.vstack([observed[n][1] for n in ("calibration", "transfer")])
            arm["metrics"]["exposed96"] = evidence.panel_metrics(old96, new96,
                np.concatenate([labels[n] for n in ("calibration", "transfer")]))
            risk_features = np.vstack([cache[n+"_hidden"] for n in ("calibration", "transfer")]).astype(float)
            arm["effective_risk96"] = float(np.sum((risk_features@effective)**2)/(2*96))
            arm["actual_risk96"] = float(np.sum((new96[:, writable].astype(float)-old96[:, writable].astype(float))**2)/(2*96))
            arm["teacher_path"] = evidence.path_metrics(observed["teacher"][1], targets, gates["rho"])
            protection = arm["metrics"]["protection"]
            arm["gates"] = dict(path_probability=arm["teacher_path"]["strict_path_floor_passed"],
                greedy_eos=arm["greedy"]["exact_sequence_including_eos"],
                protection=protection["max_logit_drift"] <= gates["protection_max_logit_drift"]
                    and protection["max_abs_nll_change"] <= gates["protection_max_abs_nll_change"]
                    and protection["top1_changes"] <= gates["protection_top1_changes_max"],
                exposed96=arm["metrics"]["exposed96"]["mean_nll_change"] <= gates["exposed96_mean_nll_increase_max"],
                fresh64=arm["metrics"]["fresh64"]["mean_nll_change"] <= gates["fresh64_mean_nll_increase_max"],
                effective_risk96=arm["effective_risk96"] <= gates["effective_risk96_max"],
                actual_risk96=arm["actual_risk96"] <= gates["actual_risk96_max"],
                features=all(arm["feature_identity"].values()),
                frozen_logits=all(x["exact_reconstruction"] for x in arm["encoding"].values()))
            arm["evaluated"] = True
        helpers.verify_head(runtime, expected)
        if runtime.state_digest(exclude_head=True) != readonly:
            raise ValueError("non-head state changed during observations")
    except BaseException as error:
        arm["errors"].append(repr(error))
        if isinstance(error, (KeyboardInterrupt, SystemExit, TimeoutError)):
            fatal = error
    finally:
        arrays.update(runtime.partial_arrays())
        arm["unfinished_observation"] = None if runtime.partial is None else {
            k: v for k, v in runtime.partial.items() if k != "pairs"}
        if arm.get("installation_started"):
            try:
                arrays["observed_rows_before_restore"] = runtime.model.embed_out.weight.detach().cpu().numpy()[writable].copy()
            except BaseException as error:
                arm["errors"].append("actual row readback: "+repr(error))
        try:
            with evidence.phase(phases, "complete_parent_restoration", runtime):
                helpers.restore_all(runtime, snapshot, manifest["parent_state_sha256"])
                helpers.verify_head(runtime, head)
                arm["parent_restored"] = True
        except BaseException as error:
            arm["errors"].append("restoration: "+repr(error))
            fatal = error
        for name, (hidden, logits) in observed.items():
            if name not in arm.get("encoding", {}):
                arrays[name+"_partial_hidden"], arrays[name+"_partial_full_logits"] = hidden, logits
        try:
            with evidence.phase(phases, "evidence_persistence", runtime):
                arm["evidence"] = evidence.save_npz(output, arm["id"]+"/ACTUAL_EVIDENCE.npz", arrays, budget)
        except BaseException as error:
            arm["errors"].append("evidence persistence: "+repr(error))
            evidence_failure = error
        arm.update(wall_seconds=time.monotonic()-start, cpu_seconds=time.process_time()-cpu,
                   model_counts={k: runtime.counter[k]-v for k, v in before.items()})
        arm["scientific_success"] = bool(arm["evaluated"] and arm["parent_restored"]
            and not arm["errors"] and all(arm.get("gates", {}).values()))
        evidence.write_new(output/(arm["id"]+"/RESULTS.json"), arm)
    if fatal is not None or evidence_failure is not None:
        raise RuntimeError("arm restoration, evidence, interruption or deadline prevents continuation") from (fatal or evidence_failure)


def execute(args):
    output = args.output.resolve()
    if output == args.model or args.model in output.parents:
        raise ValueError("output must be separate from the checkpoint directory")
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.monotonic(), time.process_time()
    result = dict(schema="pft.fresh64.actual-result.v1", complete=False, scientific_success=False,
        manifest_sha256=args.expected_manifest_sha256, phases={}, arms=[], integrity_errors=[],
        new64_tokenization_performed=False, fresh64_parent_calls=0,
        new64_tokenizations_started=0, new64_tokenizations_completed=0,
        candidate_fits=0, reverse_ad_calls=0, model_file_writes=0,
        candidate_selection_from_fresh64=False, automatic_retries=0,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    (output/"STARTED.json").write_text(json.dumps(result, indent=2)+"\n")
    runtime = snapshot = head = evidence = helpers = limiter = None
    manifest = profile = None
    bound, parent, labels, paths = {}, {}, {}, {}
    parent_saved = False
    old_handler = signal.getsignal(signal.SIGALRM)
    def timeout(_signal, _frame):
        raise TimeoutError("registered whole-study soft deadline reached")
    try:
        check_started, check_cpu = time.monotonic(), time.process_time()
        preflight = result["phases"]["preflight"] = {"complete": False}
        try:
            manifest, admission, data, profile, paths, bound = bootstrap(args)
            preflight["complete"] = True
        finally:
            preflight.update(wall_seconds=time.monotonic()-check_started, cpu_seconds=time.process_time()-check_cpu)
        evidence, helpers = load_bound("evidence", manifest), load_bound("runtime", manifest)
        import numpy as np
        from threadpoolctl import threadpool_limits, threadpool_info
        limiter = threadpool_limits(limits=profile["runtime"]["blas_threads"])
        signal.signal(signal.SIGALRM, timeout)
        signal.setitimer(signal.ITIMER_REAL, max(.001, profile["resource_limit"]["soft_stop_seconds"]-(time.monotonic()-started)))
        result.update(source_commit=manifest["source_commit"], primary_candidate=manifest["primary_candidate"],
                      model_revision=profile["model_revision"], scientific_gates=manifest["scientific_gates"],
                      bound_files={str(p): s for p, s in bound.items()},
                      bound_file_bytes=sum(p.stat().st_size for p in bound),
                      byte_accounting="Bound file sizes and output sizes; not measured network or total filesystem I/O")
        with (output/"SEALED_MANIFEST.json").open("xb") as stream:
            stream.write(args.manifest.read_bytes())
        result["arms"] = [dict(id=a["id"], index=i, started=False, evaluated=False,
            parent_restored=False, scientific_success=False, phases={}, errors=[])
            for i, a in enumerate(manifest["candidates"])]
        with evidence.phase(result["phases"], "read_sealed_candidates_and_exposed_inputs"):
            cache, candidates, contexts, labels, previous = admission.read_exposed(paths, manifest)
            if any(admission.digest(p) != s for p, s in bound.items()):
                raise ValueError("bound bytes changed after sealed candidate/input reads")
        with evidence.phase(result["phases"], "fixed_new64_preparation"):
            fresh, duplicate = admission.prepare_fresh(paths, args.model, data, previous, result)
            result["duplicate_check"] = duplicate
            result["fresh64_inputs"] = evidence.save_npz(output, "FRESH64_INPUTS.npz", fresh,
                                                        profile["resource_limit"]["output_bytes"])
            if not duplicate["passed"]:
                raise ValueError("fixed new64 duplicate check failed; offsets are not replaced")
            contexts["fresh64"], labels["fresh64"] = fresh["contexts"], fresh["labels"]
        with evidence.phase(result["phases"], "load_pinned_parent"):
            runtime, snapshot, head = helpers.load_model(args.model, profile,
                started+profile["resource_limit"]["soft_stop_seconds"])
            if not evidence.exact_words(head[cache["writable"]], candidates["parent_rows"]):
                raise ValueError("actual parent writable rows differ from sealed candidate")
            readonly = runtime.state_digest(exclude_head=True)
            result["environment"] = dict(packages=profile["packages"], threadpools=threadpool_info(),
                torch_threads=runtime.torch.get_num_threads(), interop_threads=runtime.torch.get_num_interop_threads(),
                attention="eager", use_cache=False, device="cpu", dtype="float32",
                mkldnn_enabled=bool(runtime.torch.backends.mkldnn.enabled),
                matmul_precision=runtime.torch.get_float32_matmul_precision(),
                deterministic_algorithms=runtime.torch.are_deterministic_algorithms_enabled())
        with evidence.phase(result["phases"], "parent_teacher", runtime):
            parent["teacher"] = runtime.teacher(cache["prompt"], cache["targets"])
        for name in ("protection", "calibration", "transfer"):
            with evidence.phase(result["phases"], "parent_"+name, runtime):
                parent[name] = runtime.panel(contexts[name])
        with evidence.phase(result["phases"], "cache_identity_before_new64_forward", runtime):
            result["cache_identity"] = parent_cache_check(parent, cache, cache["writable"], evidence)
            if not all(x["passed"] for x in result["cache_identity"].values()):
                raise ValueError("fresh-parent/cache semantics differ; no candidate refitting")
        with evidence.phase(result["phases"], "parent_fresh64", runtime):
            before_fresh = runtime.counter["backbone_calls"]
            try:
                parent["fresh64"] = runtime.panel(contexts["fresh64"])
            finally:
                result["fresh64_parent_calls"] = runtime.counter["backbone_calls"]-before_fresh
        with evidence.phase(result["phases"], "parent_greedy", runtime):
            result["parent_greedy"] = runtime.greedy(cache["prompt"], cache["targets"], 0)
        with evidence.phase(result["phases"], "parent_evidence", runtime):
            arrays = dict(prompt=cache["prompt"], targets=cache["targets"], writable=cache["writable"],
                          parent_rows=head[cache["writable"]].copy())
            result["parent_metrics"], result["parent_compression"] = {}, {}
            for name, (hidden, logits) in parent.items():
                stats, record = evidence.parent_statistics(hidden, logits, labels[name], cache["writable"])
                arrays.update({name+"_"+k: v for k, v in stats.items()})
                if name in contexts:
                    arrays[name+"_contexts"] = contexts[name]
                result["parent_compression"][name] = record
                result["parent_metrics"][name] = evidence.panel_metrics(logits, logits, labels[name])
            result["parent_teacher_path"] = evidence.path_metrics(parent["teacher"][1], cache["targets"], manifest["scientific_gates"]["rho"])
            result["parent_evidence"] = evidence.save_npz(output, "PARENT_STATISTICS.npz", arrays,
                                                         profile["resource_limit"]["output_bytes"])
            parent_saved = True
            if runtime.state_digest() != profile["parent_state_sha256"]:
                raise ValueError("parent state changed before candidate observations")
            helpers.verify_head(runtime, head)
        for specification, arm in zip(manifest["candidates"], result["arms"]):
            evaluate_arm(runtime, snapshot, head, readonly, cache, candidates[specification["update_key"]],
                parent, contexts, labels, manifest, arm, output, profile["resource_limit"]["output_bytes"], evidence, helpers)
    except BaseException as error:
        result.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if runtime is not None:
            try:
                with evidence.phase(result["phases"], "outer_complete_parent_restoration", runtime):
                    helpers.restore_all(runtime, snapshot, profile["parent_state_sha256"])
                    helpers.verify_head(runtime, head)
                    result["final_parent_restored"] = True
                    result["final_parent_state_sha256"] = runtime.state_digest()
            except BaseException as error:
                result["integrity_errors"].append("outer restoration: "+repr(error))
            result["model_counts"] = runtime.counter.copy()
        if evidence is not None and not parent_saved:
            try:
                arrays = {} if runtime is None else runtime.partial_arrays()
                for name, (hidden, logits) in parent.items():
                    stats, _ = evidence.parent_statistics(hidden, logits, labels[name], cache["writable"])
                    arrays.update({name+"_"+k: v for k, v in stats.items()})
                if arrays:
                    result["partial_parent_evidence"] = evidence.save_npz(output, "PARTIAL_PARENT.npz", arrays,
                                                                        profile["resource_limit"]["output_bytes"])
            except BaseException as error:
                result["integrity_errors"].append("partial evidence: "+repr(error))
        recheck_start, recheck_cpu = time.monotonic(), time.process_time()
        for path, expected in bound.items():
            try:
                if digest(path) != expected:
                    result["integrity_errors"].append("bound file changed: "+str(path))
            except BaseException as error:
                result["integrity_errors"].append("final hash: "+repr(error))
        result["phases"]["final_bound_file_hashes"] = dict(complete=not result["integrity_errors"],
            wall_seconds=time.monotonic()-recheck_start, cpu_seconds=time.process_time()-recheck_cpu)
        result.update(wall_seconds=time.monotonic()-started, cpu_seconds=time.process_time()-cpu,
            max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
            output_bytes_before_result=sum(p.stat().st_size for p in output.rglob("*") if p.is_file()))
        within_budget = profile is not None and result["wall_seconds"] <= profile["resource_limit"]["whole_process_seconds"]
        result["complete"] = bool(within_budget and "error" not in result and not result["integrity_errors"]
            and result.get("final_parent_restored") and result["arms"]
            and all(a["evaluated"] and a["parent_restored"] and not a["errors"] for a in result["arms"]))
        primary = next((a for a in result["arms"] if a["id"] == result.get("primary_candidate")), None)
        result["scientific_success"] = bool(result["complete"] and primary and primary["scientific_success"])
        payload = result if evidence is None else evidence.safe(result)
        encoded = json.dumps(payload, indent=2, allow_nan=False)+"\n"
        aliases = {str(HERE/name): "source/"+name for name in SOURCE_FILES}
        aliases[str(args.manifest)] = "sealed_candidate_manifest"
        aliases.update({str(path): "input/"+role for role, path in paths.items()})
        if profile is not None:
            aliases.update({str(args.model/name): "model/"+name for name in profile["model_files"]})
        public = public_projection(payload, aliases)
        public["publication_projection"] = dict(private_result_sha256=hashlib.sha256(encoded.encode()).hexdigest(),
            filesystem_locations_replaced=True, outcomes_and_failures_preserved=True)
        public_encoded = json.dumps(public, indent=2, allow_nan=False)+"\n"
        if profile is not None and result["output_bytes_before_result"]+len(encoded.encode())+len(public_encoded.encode())+65536 > profile["resource_limit"]["output_bytes"]:
            result["complete"] = result["scientific_success"] = False
            result["integrity_errors"].append("final evidence/publication budget reserve exceeded")
            encoded = json.dumps(evidence.safe(result), indent=2, allow_nan=False)+"\n"
            public = public_projection(evidence.safe(result), aliases)
            public["publication_projection"] = dict(private_result_sha256=hashlib.sha256(encoded.encode()).hexdigest(),
                filesystem_locations_replaced=True, outcomes_and_failures_preserved=True)
            public_encoded = json.dumps(public, indent=2, allow_nan=False)+"\n"
        with (output/"RESULTS.json").open("x") as stream:
            stream.write(encoded)
            stream.flush()
        with (output/"PUBLIC_RESULTS.json").open("x") as stream:
            stream.write(public_encoded)
            stream.flush()
        public_files = [output/"PUBLIC_RESULTS.json"]+sorted(output.rglob("*.npz"))
        public_manifest = dict(schema="pft.fresh64.public-artifacts.v1", files={
            str(p.relative_to(output)): dict(bytes=p.stat().st_size, sha256=digest(p)) for p in public_files},
            excluded_private_receipts=["STARTED.json", "SEALED_MANIFEST.json", "RESULTS.json", "*/RESULTS.json"])
        with (output/"PUBLIC_ARTIFACTS.json").open("x") as stream:
            json.dump(public_manifest, stream, indent=2)
            stream.write("\n")
        if limiter is not None:
            limiter.restore_original_limits()
        signal.signal(signal.SIGALRM, old_handler)
    print(json.dumps(dict(complete=result["complete"], scientific_success=result["scientific_success"],
        primary_candidate=result.get("primary_candidate"), arms=len(result["arms"]),
        public_result="PUBLIC_RESULTS.json", public_artifacts="PUBLIC_ARTIFACTS.json")), flush=True)
    return 0 if result["complete"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--expected-manifest-sha256", required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--mode", choices=("preflight", "execute"), default="preflight")
    args = parser.parse_args()
    args.manifest, args.model = args.manifest.resolve(), args.model.resolve()
    if args.mode == "preflight":
        manifest, _, _, _, _, bound = bootstrap(args)
        print(json.dumps(dict(preflight=True, manifest_sha256=args.expected_manifest_sha256,
            candidates=[a["id"] for a in manifest["candidates"]], bound_files=len(bound),
            model_imports=0, new64_tokenizations=0, new64_model_calls=0)))
        return 0
    if args.output is None:
        parser.error("execute requires a fresh --output directory")
    return execute(args)


if __name__ == "__main__":
    raise SystemExit(main())
