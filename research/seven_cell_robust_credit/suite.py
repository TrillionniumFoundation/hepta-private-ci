"""Offline end-to-end replay. No network, cloud allocation, activation, or test skipping on error."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from replay import HERE, digest, read, same


def main():
    parser = argparse.ArgumentParser()
    for name in ("compiler", "datasets", "rdatasets_csv", "population", "fresh"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--derivatives", type=Path, help="Original training-only CUDA output")
    parser.add_argument("--optima", type=Path, help="Original shared-budget CUDA output")
    args = parser.parse_args()
    compiler, csv, rd, cli, work = (v.resolve() for v in (args.compiler, args.datasets,
                                                         args.rdatasets_csv, args.population, args.fresh))
    for f in (csv/"ionosphere.csv", rd/"datasets"/"CO2.csv", rd/"MASS"/"fgl.csv",
              rd/"DAAG"/"leafshape.csv", compiler/"hepta"/"__main__.py", cli):
        if not f.is_file():
            parser.error("missing "+str(f))
    work.mkdir(mode=0o700)
    complete, abi = work/"complete", work/"set"
    status = dict(population=digest(cli), published_cli=digest(cli)==read("combined.json")["cli"]["executable_sha256"],
                  offline=True, checks=[], cuda_derivatives="skipped", cuda_optima="skipped")
    def call(label, script, *argv):
        print("Running", label, flush=True)
        with (work/(label+".out")).open("xb") as out, (work/(label+".err")).open("xb") as err:
            subprocess.run([sys.executable, "-B", HERE/script, *argv],
                           cwd=work, check=True, stdout=out, stderr=err)
        status["checks"].append(label)
        return work/(label+".out")

    def checked(label, record, script, *argv):
        actual = json.loads(call(label, script, *argv).read_bytes())
        same(actual, read(record), label)

    call("population", "replay.py", compiler, csv, complete, "--population", cli)
    checked("load", "artifact_runs.json", "artifact_set.py", "qualify", compiler, complete, abi)
    r = rd/"datasets"
    opts = []
    if args.derivatives:
        opts = ["--cuda-output", args.derivatives.resolve()]
        status["cuda_derivatives"] = "archived matrix"
    call("eligibility", "replay_eligibility.py", compiler, r, work/"sensitivity", *opts)

    f = work/"policies"
    checked("factorial_freeze", "factorial_lock.json", "factorial.py", "freeze", rd, abi, f)
    checked("factorial_score", "factorial_scores.json", "factorial.py", "score",
            rd, abi, f, HERE/"factorial_lock.json")
    checked("delivery", "factorial_io.json", "factorial_io.py", "run", rd, abi, f, work/"delivery")
    s, a = work/"actions", work/"training"
    joint = abi/"shared_credit.so"
    checked("shared_freeze", "shared_lock.json", "shared.py", "freeze", rd, abi, joint, s, a)
    checked("shared_score", "shared_scores.json", "shared.py", "score",
            rd, abi, joint, s, HERE/"shared_lock.json")
    program = work/"cuda.py"
    call("cuda_source", "shared_check.py", "generate", a, program)
    same(digest(program), read("shared_device.json")["program_sha256"], "A-only code")
    expected = read("shared_validation.json")
    opts = []
    if args.optima:
        same(digest(args.optima), read("shared_device.json")["sha256"], "archived shared output")
        opts = [args.optima.resolve()]
        status["cuda_optima"] = "archived matrix"
    else:
        expected["checked_against_gpu"] = False
    actual = call("exhaustive", "shared_check.py", "check", a, s, work/"cpu.npy", *opts)
    same(json.loads(actual.read_bytes()), expected, "optima")
    checked("cross", "cross.json", "cross.py", rd, complete, joint)
    checked("evaluator", "evaluator.json", "evaluator.py", rd, complete, joint, abi/"held_out.so")
    for name, flags in (("loop", []), ("special", ["--specialized"])):
        call(name, "batch_gate.py", compiler, complete, work/name, *flags)
        current = json.loads((work/name/"batch.json").read_bytes())
        previous = read("batch_"+name+".json")
        for rec in (current, previous):
            for key in ("cc", "times_ns", "ns_median_p95"):
                rec.pop(key)
        same(current, previous, "batch execution")
    env = dict(os.environ, COUNTS=str(complete/"first"/"counts.npy"), CREDIT_LIBRARY=str(abi/"credit.so"),
               LEDGER=str(complete/"first"/"masks.json"), READ_LIBRARY=str(abi/"read.so"),
               ROLE_LIBRARIES=str(abi), TEMPORAL_LIBRARY=str(abi/"temporal.so"),
               ELIGIBILITY_LIBRARY=str(abi/"eligibility.so"), RDATA_DIR=str(r), HIA_SET=str(abi))
    with (work/"tests.log").open("xb") as out:
        subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-v"], cwd=HERE,
                       env=env, stdout=out, stderr=subprocess.STDOUT, check=True)
    status["checks"].append("unittest")
    status["artifacts"] = digest(abi/"manifest.json")
    status["completed"] = True
    with (work/"done.json").open("x") as out:
        out.write(json.dumps(status, sort_keys=True, indent=2)+"\n")
    print(json.dumps(status, sort_keys=True))


if __name__ == "__main__":
    main()
