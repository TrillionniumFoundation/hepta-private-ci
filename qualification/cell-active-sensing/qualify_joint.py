"""Fresh native build and exact rational correlated-belief qualification."""

import argparse
import gzip
import json
import os
from pathlib import Path
import platform
import sys
import time

from joint_belief import NativeJoint
from joint_cases import SEED, bounds, numeric, quantization, wrapper
from native_voi import COMPILER_COMMIT, digest
from qualify_voi import git, require, write_json

HERE = Path(__file__).resolve().parent
FILES = ("joint_voi_q24.hepta", "joint_belief.py", "joint_cases.py", "qualify_joint.py",
         "JOINT_DERIVATION.md", "native_voi.py", "qualify_voi.py")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stage", choices=("development", "formal"), required=True)
    parser.add_argument("--source-commit")
    args = parser.parse_args()
    repository, compiler = HERE.parents[1], args.compiler.resolve()
    require(git(compiler, "rev-parse", "HEAD").decode().strip() == COMPILER_COMMIT, "compiler pin differs")
    require(not git(compiler, "status", "--porcelain", "--untracked-files=no"), "compiler tree changed")
    require(not any(k.startswith("HEPTA_HIA_") for k in os.environ), "inherited HIA backend selection")
    sources = {name: (HERE/name).read_bytes() for name in FILES}
    if args.stage == "formal":
        require(args.source_commit and len(args.source_commit) == 40, "formal source commit required")
        for name, raw in sources.items():
            relative = (HERE/name).relative_to(repository).as_posix()
            require(git(repository, "show", args.source_commit+":"+relative) == raw, "uncommitted formal source")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    report = dict(schema="hepta.cell.joint-information-value-qualification.v1", status="STARTED", stage=args.stage,
        source_commit=args.source_commit, compiler_commit=COMPILER_COMMIT, seed=SEED,
        python=platform.python_version(), source_files={k: digest(v) for k, v in sources.items()},
        task_confirmation_generated=False, owner_or_external_probe_executed=False,
        learned_association=False, architecture_advantage=False, rsi=False)
    write_json(output/"REPORT.json", report)
    records, kernel = [], None
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        sys.path.insert(0, str(compiler))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        core = assemble_program(sources["joint_voi_q24.hepta"])
        (output/"Core.json").write_bytes(core.canonical_bytes)
        builds = {}
        for kind, suffix in (("object", "o"), ("shared", "so")):
            builds[kind] = build_core(core, output/("joint_voi."+suffix), backend="native", kind=kind)
        identity = dict(artifact_sha256=builds["shared"]["artifact_sha256"],
            core_sha256=builds["shared"]["core_sha256"], source_sha256=digest(sources["joint_voi_q24.hepta"]),
            compiler_commit=COMPILER_COMMIT)
        kernel = NativeJoint(output/"joint_voi.so", identity)
        report.update(builds=builds, native_identity=identity, numeric=numeric(kernel, records),
                      quantization=quantization(kernel, records), association=bounds(records), wrapper=wrapper(kernel))
        require(all((HERE/k).read_bytes() == v for k,v in sources.items()), "source changed during qualification")
        require(not git(compiler, "status", "--porcelain", "--untracked-files=no"), "compiler mutated")
        report.update(status="PASS_FINITE_NATIVE_JOINT_INFORMATION_VALUE", exact_integer_error=0)
    except Exception as error:
        report.update(status="FAILED", error=repr(error))
        raise
    finally:
        for name, raw in sources.items():
            (output/name).write_bytes(raw)
        corpus = ("\n".join(json.dumps(v,separators=(",", ":")) for v in records)+"\n").encode()
        (output/"CASES.jsonl.gz").write_bytes(gzip.compress(corpus, mtime=0))
        report.update(native_calls=kernel.calls if kernel else 0, records=len(records), cases_sha256=digest(corpus),
                      wall_seconds=time.perf_counter()-wall, cpu_seconds_this_process=time.process_time()-cpu)
        write_json(output/"REPORT.json", report)
    print(json.dumps({k:v for k,v in report.items() if k not in ("builds", "source_files")}))


if __name__ == "__main__":
    main()
