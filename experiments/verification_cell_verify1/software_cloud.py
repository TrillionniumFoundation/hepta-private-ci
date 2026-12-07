"""Kaggle experiment body with complete, bounded success/failure artifacts.

The provider process finishing means that diagnostic transport finished. The
separate experiment status remains FAILED unless every scientific stage passes.
Model assets and intermediate files live outside the provider output directory.
"""

import gc
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
import tarfile
import time
import traceback
import unittest


def fresh_live_check(root, manifest, manifest_sha):
    from .model_protocol import digest
    from .software_service import LivePredictor, REQUEST_SCHEMA, export_bundle
    from .software_tasks import BUILDERS, CONTEXTS, execute

    checkpoint = root/"live_checkpoint.json"
    exported = export_bundle(root/"pilot", checkpoint)
    worker = LivePredictor(directory=root/"live", session_id="cloud/live-after-frozen-fit/v1", assets=manifest,
        assets_sha=manifest_sha, checkpoint=checkpoint, checkpoint_sha=exported["bundle_sha256"], device="cpu")
    rng, records = random.Random(931701), []
    for index, (family, builder) in enumerate(BUILDERS.items()):
        task = builder(rng, 64+index)
        candidates, private = [], []
        # Controlled correct/mutant pair; the inference service receives no labels.
        sources = task["sources"][:2]
        rng.shuffle(sources)
        for source in sources:
            public = dict(schema="hepta.software-view.v1", context=CONTEXTS[family], specification=task["spec"], source=source)
            identifier = digest(public)
            candidates.append(dict(candidate_id=identifier, view=public))
            private.append(dict(task_id=identifier, public=public, family=family, parameters=task["parameters"], inputs=task["inputs"]))
        request = dict(schema=REQUEST_SCHEMA, request_id=f"fresh-live/{index}", candidates=candidates)
        response = worker.predict(request)
        # Only now obtain external software outcomes in actual child processes.
        outcomes = [execute(case) for case in private]
        records.append(dict(request=request, response=response, outcomes=outcomes))
    (root/"live_smoke.json").write_text(json.dumps(dict(schema="hepta.software-live-smoke.v1", records=records,
        scope="fresh live backend and cold readout continuity; controlled pairs, no population benefit claim"), sort_keys=True))
    return dict(requests=len(records), actual_feature_forwards=worker.journal.counters["forward_passes"],
                outcome_executions=sum(len(row["outcomes"]) for row in records), checkpoint=exported)


def run(root, output, package_sha):
    root, output = Path(root), Path(output)
    started = time.perf_counter()
    result = dict(schema="hepta.software-cloud-result.v2", status="STARTED", package_sha256=package_sha,
                  python=platform.python_version(), device="cpu", transport_status="WRITING")
    try:
        import torch
        torch.set_num_threads(min(4, os.cpu_count() or 1))
        result.update(torch=torch.__version__, cpu_threads=torch.get_num_threads())
        print(json.dumps(dict(phase="cpu_torch_observed", **result)), flush=True)
        install = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "transformers==4.57.3", "huggingface-hub==0.36.0"],
                                 capture_output=True, text=True, timeout=300)
        (root/"dependency_install.json").write_text(json.dumps(dict(returncode=install.returncode, stdout=install.stdout, stderr=install.stderr)))
        if install.returncode:
            raise RuntimeError("pinned inference dependencies failed to install")
        names = ("test_torch_backend", "test_software_tasks", "test_software_backend", "test_software_readouts",
                 "test_software_runner", "test_software_audit", "test_software_service")
        suite = unittest.defaultTestLoader.loadTestsFromNames(["experiments.verification_cell_verify1."+name for name in names])
        checked = unittest.TextTestRunner(verbosity=2).run(suite)
        result["runtime_tests"] = dict(run=checked.testsRun, failures=len(checked.failures), errors=len(checked.errors), skipped=len(checked.skipped))
        if not checked.wasSuccessful() or checked.skipped:
            raise RuntimeError("actual runtime tests did not pass")
        from .prepare_models import prepare
        manifest, sha = prepare(root/"assets")
        result["asset_manifest_sha256"] = sha
        print(json.dumps(dict(phase="pinned_assets_ready", manifest_sha256=sha)), flush=True)
        from .software_runner import run as run_pilot
        native = run_pilot(root/"pilot", manifest, sha, device="cpu", groups=2)
        result.update(status=native["status"], result=native)
        if native["status"] == "COMPLETED":
            from .software_audit import audit
            result["independent_audit"] = audit(root/"pilot")
            if not result["independent_audit"]["all_gates_pass"]:
                raise RuntimeError("actual source/feature/outcome audit failed")
            gc.collect()
            result["fresh_live_check"] = fresh_live_check(root, manifest, sha)
    except BaseException as error:
        result.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        result.update(wall_seconds=time.perf_counter()-started, transport_status="RESULT_WRITTEN")
        (output/"software_result.json").write_text(json.dumps(result, sort_keys=True, indent=2))
        with tarfile.open(output/"software_evidence.tar.gz", "w:gz") as archive:
            for path in sorted(root.rglob("*")):
                relative = path.relative_to(root)
                if path.is_file() and ("assets" not in relative.parts or path.name == "manifest.json") and "__pycache__" not in relative.parts:
                    archive.add(path, arcname=relative.as_posix())
        print(json.dumps(dict(phase="experiment_finished", status=result["status"], transport_status=result["transport_status"],
                             error=result.get("error") or result.get("result", {}).get("error"), wall_seconds=result["wall_seconds"])), flush=True)
    # Return normally even on FAILED: the router still must publish its execution
    # manifest. Readers must check experiment status, never infer success from exit 0.
    return result
