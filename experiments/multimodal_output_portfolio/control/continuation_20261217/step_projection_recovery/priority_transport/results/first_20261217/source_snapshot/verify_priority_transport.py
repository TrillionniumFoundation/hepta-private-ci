"""Prospective byte-only synthetic cohorts; no real provider or scientific data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import types
from unittest import mock
import zipfile

PINS = {
    "priority_common": "5d4a74a429bb453e4d863d6569c9cf762e70c3962c2e574e60fc08375ce01b4e",
    "priority_writer": "d0486a1e847da35e97f0100418b4df15e06ccd8d45a2d6b7c873432c1d08d46a",
    "priority_reader": "bd35ae69e64de72150a107220ecdfde5302815e1a9041403acbaa1bb09a22f1a",
}


def require(value, message):
    if not value:
        raise AssertionError(message)


def load_modules(directory):
    if sys.flags.optimize != 0:
        raise RuntimeError("optimized Python is outside this engineering gate")
    modules = []
    for name, expected in PINS.items():
        raw = (directory / (name + ".py")).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == expected, "source pin changed")
        module = types.ModuleType(name)
        module.__file__ = str(directory / (name + ".py"))
        sys.modules[name] = module
        exec(compile(raw, module.__file__, "exec"), module.__dict__)
        modules.append(module)
    return modules


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    directory, refs, output = Path(__file__).resolve().parent, Path(args.reference_root), Path(args.output)
    c, writer, reader = load_modules(directory)
    science = c.Science((refs / "frozen_inventory.json").read_bytes(), (refs / "original_base_manifest.json").read_bytes())
    contract = json.loads(json.loads((refs / "contract_derivation.json").read_bytes())["canonical_json"])
    require(c.digest(c.canonical(contract)) == science.inventory["frozen_contract"]["sha256"], "fixture contract identity")
    wrapper = b"# Synthetic transport byte fixture; never submitted or executed.\n"
    identity = c.Identity("synthetic-priority-gate-only", c.digest(wrapper))
    groups, rejections = [], []
    started = time.monotonic()

    def fixture(parent, label, *, missing=None, large=None, reported=True):
        home = parent / label
        home.mkdir()
        root = home / "task"
        root.mkdir()
        for name in science.order:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            raw = b"synthetic opaque bytes: " + name.encode() + b"\n"
            if name in science.pins:
                raw = (refs / name).read_bytes()
                require({"bytes": len(raw), "sha256": c.digest(raw)} == science.pins[name], "frozen reference pin")
            path.write_bytes(raw)
        (root / "cloud_step_projection_bundle.py").write_bytes(wrapper)
        for name in ("logs/step_projection.stdout.txt", "logs/step_projection.stderr.txt"):
            (root / name).write_bytes(b"")
        provenance = {"schema": "hepta-public-pinned-inputs-v1", "commit": c.COMMIT,
                      "synthetic_fixture": True, "files": [{"path": n, **v} for n, v in science.inputs.items()]}
        (root / "input_provenance.json").write_bytes(c.encode(provenance))
        result = {"protocol": "generator-step-projection-v1", "complete": reported, "synthetic_fixture": True,
                  "sources": json.loads((refs / "sources/source_manifest.json").read_bytes()),
                  "source_manifest_sha256": science.inventory["source_manifest"]["sha256"],
                  "contract": contract, "contract_sha256": science.inventory["frozen_contract"]["sha256"],
                  "unhashed_artifact_names": []}
        (root / c.OUT / "result.json").write_bytes(c.encode(result))
        for name in ("selection_freeze.json", "engineering_preflight.json"):
            (root / c.OUT / name).write_bytes(c.encode({"synthetic_fixture": True, "complete": reported}))
        if large:
            (root / large).write_bytes(bytes(range(256)) * 8192)
        entries = [{"path": Path(n).name, "bytes": (root / n).stat().st_size,
                    "sha256": hashlib.sha256((root / n).read_bytes()).hexdigest()}
                   for n in science.tiers["full"] if n != c.OUT + "artifact-manifest.json"]
        (root / c.OUT / "artifact-manifest.json").write_bytes(c.encode({
            "complete": reported, "request_id": c.SCIENCE, "unhashed_artifact_names": [], "files": entries}))
        if missing:
            (root / missing).unlink()
        return home, root

    def run_pack(home, root, budget=None):
        prepared = writer.PreparedExports(home / "exports", identity, budget or c.Budget())
        delivery = writer.pack(root, prepared, science, deadline=time.monotonic() + 4)
        require(set(p.name for p in prepared.directory.iterdir()) == set(c.NAMES), "all 30 paths must exist")
        for part in c.PARTS:
            with zipfile.ZipFile(prepared.directory / part) as bundle:
                require(bundle.testzip() is None, "published ZIP invalid")
        return prepared, delivery

    def provider(home, exports, *, exit_code=0, omit=None, budget=None):
        budget = budget or c.Budget()
        cache = home / "cache"
        cache.mkdir()
        job = "00000000-0000-4000-8000-000000000001"
        fixed = {"job_id": job, "payload_sha256": "f" * 64, "endpoint": "synthetic-endpoint",
                 "kernel_id": "synthetic-kernel", "session_id": "synthetic-session"}
        entries = {}
        for name in tuple(c.NAMES) + ("stdout", "stderr"):
            if name == omit:
                continue
            raw = b"" if name in ("stdout", "stderr") else (exports / name).read_bytes()
            sha = hashlib.sha256(raw).hexdigest()
            (cache / sha).write_bytes(raw)
            suffix = name + ".bin" if name in ("stdout", "stderr") else "work/" + name
            entries[name] = {"remote_path": "/content/hepta_jobs/" + job + "/" + suffix,
                             "sha256": sha, "size": len(raw)}
        manifest = c.encode({**fixed, "entries": entries, "errors": []})
        terminal = c.encode({**fixed, "state": "succeeded" if exit_code == 0 else "failed", "exit_code": exit_code,
                             "execution_started": True, "cloud_execution_stopped": True, "cloud_process_group_alive": False,
                             "artifact_manifest_sha256": c.digest(manifest), "artifact_manifest_size": len(manifest)})
        execute = c.encode({"ok": True, "result": {"schema": "hepta-compute-job-v1", "request_id": identity.transport_request_id,
                            "provider": "colab", "adapter_job_id": job, "intent": {"source_sha256": identity.wrapper_sha256,
                            "accelerator": "T4", "timeout": 600, "artifacts": list(c.NAMES)},
                            "receipts": {"submit_local": {**fixed, "code_sha256": identity.wrapper_sha256}}}})
        anchors = {}
        for name, raw in (("manifest", manifest), ("terminal", terminal), ("execute", execute)):
            path = home / (name + ".json")
            path.write_bytes(raw)
            anchors[name] = (path, c.digest(raw))
        return cache, anchors, entries

    def audit(home, exports, *, exit_code=0, omit=None, budget=None, name="audit"):
        cache, anchors, entries = provider(home, exports, exit_code=exit_code, omit=omit, budget=budget)
        report = reader.verify(cache, home / name, anchors, identity, science, budget or c.Budget())
        return report, cache, anchors, entries

    with tempfile.TemporaryDirectory(prefix="priority-fixtures-", dir=output.parent) as temporary:
        base = Path(temporary)
        p = writer.PreparedExports(base / "initialized", identity)
        require(len(list(p.directory.iterdir())) == 30, "initial file set")
        for name in tuple(c.ALIASES) + (c.INDEX, c.DELIVERY):
            require(json.loads((p.directory / name).read_bytes())["schema"] == "hepta-transport-missing-v1", "typed initial metadata")
        ih = base / "initial_failure"
        ih.mkdir()
        ir, _, _, _ = audit(ih, p.directory, exit_code=1)
        require(not ir["integrity_complete"] and ir["direct_core"]["all_four_declared_alias_bytes_retained"]
                and not ir["direct_core"]["all_four_reported_science_jsons_retained"], "initial failure exports")
        groups.append({"id": "T1", "pass": True, "declared_paths": 30, "initial_failure_received": True})

        home, root = fixture(base, "complete")
        before = {n: (root / n).read_bytes() for n in science.order}
        prepared, delivery = run_pack(home, root)
        report, cache, anchors, entries = audit(home, prepared.directory)
        require(delivery["required_exit_code"] == 0 and report["integrity_complete"], "complete round trip")
        for name in science.order:
            require((home / "audit" / name).read_bytes() == before[name] == (root / name).read_bytes(), "byte preservation")
        require([report["tiers"][k]["received"] for k in ("core", "primary", "finite", "full")] == [4, 95, 131, 167], "tier coverage")
        require(not report["independent_metrics_verified"] and not report["release_ready"], "no science/release promotion")
        groups.append({"id": "T2", "pass": True, "exact_original_files": 181, "tiers": report["tiers"]})

        outcomes = []
        for label, missing, reported in (("missing_weight", c.OUT + "weights_37_ordinary_native.pt", True),
                                         ("missing_core", c.OUT + "result.json", True), ("reported_failure", None, False),
                                         ("unbound_original_row", None, False)):
            h, r = fixture(base, label, missing=missing, reported=reported)
            if label == "unbound_original_row":
                name = "training_11_hepta_native.json"
                res = json.loads((r / c.OUT / "result.json").read_bytes())
                res["unhashed_artifact_names"] = [name]
                raw = c.encode(res)
                (r / c.OUT / "result.json").write_bytes(raw)
                mf = json.loads((r / c.OUT / "artifact-manifest.json").read_bytes())
                mf["files"] = [v for v in mf["files"] if v["path"] != name]
                mf["unhashed_artifact_names"] = [name]
                next(v for v in mf["files"] if v["path"] == "result.json").update(bytes=len(raw), sha256=c.digest(raw))
                (r / c.OUT / "artifact-manifest.json").write_bytes(c.encode(mf))
            pp, dd = run_pack(h, r)
            rr, _, _, _ = audit(h, pp.directory, exit_code=1)
            require(dd["required_exit_code"] == 1 and not dd["complete"], "partial/failed source must require nonzero")
            if label == "missing_weight":
                require(rr["tiers"]["primary"]["bytes_complete"] and rr["tiers"]["finite"]["bytes_complete"]
                        and not rr["full_scientific_evidence_received"], "partial must retain lower tiers only")
            elif label == "missing_core":
                require(not rr["integrity_complete"] and json.loads((pp.directory / "00_result.json").read_bytes())["schema"]
                        == "hepta-transport-missing-v1", "missing core is transport-only")
            elif label == "reported_failure":
                require(rr["integrity_complete"] and rr["scientific_complete_reported"] is False, "all bytes do not imply successful science")
            else:
                require(rr["transport_tiers"]["full"]["bytes_complete"] and not rr["tiers"]["primary"]["bytes_complete"]
                        and not rr["science_metadata_hash_links_verified"] and not rr["full_scientific_evidence_received"],
                        "unbound transport bytes cannot become original-manifest-bound science")
            outcomes.append({"case": label, "required_exit_code": dd["required_exit_code"],
                             "full_science_bytes": rr["full_scientific_evidence_received"]})
        groups.append({"id": "T3", "pass": True, "cases": outcomes})

        h, r = fixture(base, "cap", large=c.OUT + "step_witnesses_11_hepta_native.pt")
        small = c.Budget(total=2 * 1024 * 1024, part=300000, payload=c.CHUNK)
        pp, dd = run_pack(h, r, small)
        require(dd["required_exit_code"] == 1 and any("aggregate" in x["message"] for x in dd["errors"]), "reserved aggregate cap")
        rr, _, _, _ = audit(h, pp.directory, exit_code=1, budget=small)
        require(not rr["full_scientific_evidence_received"] and rr["tiers"]["primary"]["bytes_complete"]
                and rr["tiers"]["finite"]["bytes_complete"] and "failure" not in rr,
                "unfinished tail declaration must not discard valid primary/finite bytes")
        idx = json.loads((pp.directory / c.INDEX).read_bytes())
        declared_sizes = sum(v["bytes"] or 0 for v in idx["files"])
        require(declared_sizes > small.total, "partial-tail fixture must exceed the declared-size sum")
        ah, ar = fixture(base, "alias_reservation", missing=c.OUT + "selection_freeze.json")
        ab = c.Budget(aliases=65536)
        raw = (ar / c.OUT / "result.json").read_bytes()
        require(len(raw) < ab.aliases - 1, "alias fixture headroom")
        raw += b" " * (ab.aliases - 1 - len(raw))
        (ar / c.OUT / "result.json").write_bytes(raw)
        am = json.loads((ar / c.OUT / "artifact-manifest.json").read_bytes())
        next(v for v in am["files"] if v["path"] == "result.json").update(bytes=len(raw), sha256=c.digest(raw))
        (ar / c.OUT / "artifact-manifest.json").write_bytes(c.encode(am))
        ap = writer.PreparedExports(ah / "exports", identity, ab)
        original_publish, observed_alias_sums = ap.publish, []
        def checked_publish(name, temporary):
            original_publish(name, temporary)
            if name in c.ALIASES:
                actual = sum((ap.directory / n).stat().st_size for n in c.ALIASES)
                require(actual <= ab.aliases, "transient alias aggregate overflow")
                observed_alias_sums.append(actual)
        with mock.patch.object(ap, "publish", side_effect=checked_publish):
            ad = writer.pack(ar, ap, science, deadline=time.monotonic()+4)
        require(ad["required_exit_code"] == 1 and observed_alias_sums
                and json.loads((ap.directory / "00_result.json").read_bytes())["schema"] == "hepta-transport-missing-v1",
                "near-cap raw alias must retain its placeholder")
        groups.append({"id": "T4", "pass": True, "reserved_cap": small.total, "exit": dd["required_exit_code"],
                       "declared_partial_sizes": declared_sizes, "primary_and_finite_retained": True,
                       "alias_cap": ab.aliases, "actual_alias_sums_after_each_publication": observed_alias_sums})

        ih = base / "core_first"
        ih.mkdir()
        ic, ia, ie = provider(ih, prepared.directory)
        for name in (c.INDEX, c.DELIVERY) + c.PARTS:
            (ic / ie[name]["sha256"]).unlink(missing_ok=True)
        cr = reader.verify(ic, ih / "audit", ia, identity, science)
        require(cr["direct_core"]["all_four_reported_science_jsons_retained"] and not cr["integrity_complete"]
                and not cr["direct_core"]["source_identity_verified"], "core-first independent raw retention")
        for name in c.ALIASES:
            require((ih / "audit/direct_core" / name).read_bytes() == (prepared.directory / name).read_bytes(), "core-first exact bytes")
        missing_part = next(n for n in c.PARTS if entries[n]["size"] > 22)
        original = (cache / entries[missing_part]["sha256"]).read_bytes()
        (cache / entries[missing_part]["sha256"]).unlink()
        partial = reader.verify(cache, home / "interrupted", anchors, identity, science)
        require(not partial["integrity_complete"] and len(partial["provider_verified_aliases_available"]) == 4, "interrupted CAS retains core aliases")
        (cache / entries[missing_part]["sha256"]).write_bytes(original)
        resumed = reader.verify(cache, home / "resumed", anchors, identity, science)
        require(resumed["integrity_complete"] and resumed["adapter_job_id"] == report["adapter_job_id"], "same-anchor cache resume")
        groups.append({"id": "T5", "pass": True, "core_first_raw_four": True,
                       "kind": "simulated missing CAS file; no collector process was launched or killed"})

        def mutation(label, change, expected_message, *, omit=None):
            h = base / label
            h.mkdir()
            exports = h / "exports"
            shutil.copytree(prepared.directory, exports)
            change(exports)
            rr, _, _, _ = audit(h, exports, omit=omit)
            require(not rr["integrity_complete"] and "failure" in rr, "negative case not rejected: " + label)
            require(expected_message in rr["failure"]["message"], "wrong rejection: " + label)
            rejections.append({"case": label, "failure": rr["failure"]})

        def rewrite_index(exports, value):
            raw = value if type(value) is bytes else c.encode(value)
            (exports / c.INDEX).write_bytes(raw)
            d = json.loads((exports / c.DELIVERY).read_bytes())
            d["index"] = {"bytes": len(raw), "sha256": c.digest(raw)}
            (exports / c.DELIVERY).write_bytes(c.encode(d))

        mutation("alias_changed", lambda e: (e / "00_result.json").write_bytes((e / "00_result.json").read_bytes() + b" "), "alias binding mismatch")
        def bad_chunk(exports):
            idx = json.loads((exports / c.INDEX).read_bytes())
            name = next(v["path"] for v in idx["artifacts"] if v["chunk_count"])
            with zipfile.ZipFile(exports / name) as z:
                data = [(v.filename, z.read(v)) for v in z.infolist()]
            data[-1] = (data[-1][0], (b"X" + data[-1][1][1:]) if data[-1][1] else b"X")
            with zipfile.ZipFile(exports / name, "w", compression=zipfile.ZIP_STORED) as z:
                for member, raw in data:
                    z.writestr(member, raw)
            raw = (exports / name).read_bytes()
            row = next(v for v in idx["artifacts"] if v["path"] == name)
            row.update(bytes=len(raw), sha256=c.digest(raw))
            rewrite_index(exports, idx)
        mutation("inner_chunk_changed", bad_chunk, "chunk SHA mismatch")
        def bad_path(exports):
            idx = json.loads((exports / c.INDEX).read_bytes())
            idx["files"][0]["path"] = "../outside"
            rewrite_index(exports, idx)
        mutation("path_escape", bad_path, "deterministic file prefix/order")
        mutation("duplicate_json", lambda e: rewrite_index(e, b'{"schema":"duplicate",' + (e / c.INDEX).read_bytes()[1:]), "duplicate JSON key")
        mutation("succeeded_missing_export", lambda _: None, "provider success requires all declared artifacts", omit=c.PARTS[-1])
        groups.append({"id": "T6", "pass": True, "rejections": list(rejections)})

        h = base / "post_read_change"
        h.mkdir()
        cc, aa, ee = provider(h, prepared.directory)
        watched, original_hash, fired = cc / ee[c.INDEX]["sha256"], c.file_bytes, [False]
        def changed(path, cap, *, keep=False):
            value = original_hash(path, cap, keep=keep)
            if Path(path) == watched and keep and not fired[0]:
                fired[0] = True
                watched.write_bytes(watched.read_bytes() + b" ")
            return value
        with mock.patch.object(c, "file_bytes", side_effect=changed):
            rr = reader.verify(cc, h / "audit", aa, identity, science)
        require(fired[0] and not rr["integrity_complete"] and "changed" in rr["failure"]["message"], "post-read rehash")
        groups.append({"id": "T7", "pass": True, "failure": rr["failure"]})

        rejected = []
        checks = [("bool_budget", lambda: c.Budget(total=True).validate()),
                  ("raised_cap", lambda: c.Budget(total=536870913).validate()),
                  ("old_source_identity", lambda: c.Identity("fixture", c.OLD_WRAPPER).validate()),
                  ("reused_writer", lambda: writer.pack(root, prepared, science, deadline=time.monotonic()+4))]
        for label, fn in checks:
            try:
                fn()
            except (ValueError, OSError) as exc:
                rejected.append({"case": label, "exception": type(exc).__name__})
            else:
                raise AssertionError("domain case accepted: " + label)
        for label, budget in (("small_initial_item", c.Budget(index=64)),
                             ("small_initial_total", c.Budget(total=3000, part=1024, payload=512, aliases=4096,
                                                              index=1024, delivery=1024, stdout=1, stderr=1,
                                                              optional_provider_manifest=1))):
            target = base / label
            try:
                writer.PreparedExports(target, identity, budget)
            except ValueError as exc:
                require(not target.exists() and not Path(str(target) + "-staging").exists(), "initial cap wrote before validation")
                rejected.append({"case": label, "exception": type(exc).__name__})
            else:
                raise AssertionError("initial bound accepted")
        for label, value in (("infinite_deadline", float("inf")), ("nan_deadline", float("nan"))):
            pp = writer.PreparedExports(base / label, identity)
            try:
                writer.pack(root, pp, science, deadline=value)
            except ValueError as exc:
                rejected.append({"case": label, "exception": type(exc).__name__})
            else:
                raise AssertionError("nonfinite deadline accepted")
        pp = writer.PreparedExports(base / "overlap", identity)
        try:
            writer.pack(pp.staging, pp, science, deadline=time.monotonic()+4)
        except ValueError as exc:
            require("disjoint" in str(exc), "wrong overlap rejection")
            rejected.append({"case": "staging_source_overlap", "exception": type(exc).__name__})
        else:
            raise AssertionError("staging source overlap accepted")
        require(len(rejected) == 9, "domain rejection count")
        groups.append({"id": "T8", "pass": True, "rejections": rejected})
    for name, expected in PINS.items():
        require(hashlib.sha256((directory / (name + ".py")).read_bytes()).hexdigest() == expected, "final source pin")
    report = {"schema": "hepta-priority-transport-synthetic-gate-v1", "complete": True, "groups": groups,
              "source_pins": PINS, "optimize": sys.flags.optimize, "elapsed_seconds": time.monotonic()-started,
              "real_provider_requests": 0, "scientific_source_imports": 0, "model_calls": 0,
              "science_arrays_examined": False, "durable_collector_restart_tested": False,
              "fixed_sources_were_copied_as_bytes_only": True}
    with output.open("xb") as stream:
        stream.write(c.encode(report))
    print(json.dumps({"complete": True, "groups": len(groups), "model_calls": 0, "real_provider_requests": 0}))


if __name__ == "__main__":
    main()
