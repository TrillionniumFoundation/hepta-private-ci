"""Run all fifteen new headroom tests, retaining the 396-request real fixture."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import unittest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(args.source_manifest.parent))
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import verify_source
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_headroom_v3 import PROTOCOL
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_partition_v3 import EXPECTED_TESTS, QUALIFICATION_SCHEMA
    import torch
    import numpy
    import PIL

    verify_source(args.source_manifest, args.source_sha256)
    torch.set_num_threads(1)
    os.environ["HEPTA_HEADROOM_SOURCE_MANIFEST"] = str(args.source_manifest)
    os.environ["HEPTA_HEADROOM_SOURCE_SHA256"] = args.source_sha256
    os.environ["HEPTA_QUALIFICATION_OUTPUT_ROOT"] = str(args.output / "actual_outputs")
    names = ["test_sampled_branch_predictor_v3", "test_sampled_branch_study_v3",
             "test_sampled_branch_analysis_v3", "test_sampled_branch_partition_v3"]
    names = ["experiments.multimodal_output_portfolio.joint_hepta_20261029." + name for name in names]
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromNames(names))
    verify_source(args.source_manifest, args.source_sha256)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    receipt = {"schema": QUALIFICATION_SCHEMA, "source_manifest_sha256": args.source_sha256,
        "protocol_sha256": hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(), "ran": result.testsRun,
        "errors": len(result.errors), "failures": len(result.failures), "skipped": len(result.skipped),
        "success": result.wasSuccessful() and result.testsRun == EXPECTED_TESTS and not result.skipped,
        "formal_TRAIN_CAL_accessed": False, "integration_actual_requests": 396,
        "integration_expected_successful_media_files": 1584, "retained_all_partial_outputs": True,
        "python": sys.version, "platform": platform.platform(), "torch": torch.__version__,
        "numpy": numpy.__version__, "Pillow": PIL.__version__, "torch_threads": torch.get_num_threads(),
        "device": "cpu", "wall_seconds": time.perf_counter() - started,
        "process_cpu_seconds_since_child_start": usage.ru_utime + usage.ru_stime}
    with (args.output / "TEST_RESULT.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True); stream.write("\n")
    print(json.dumps(receipt, sort_keys=True), flush=True)
    return 0 if receipt["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
