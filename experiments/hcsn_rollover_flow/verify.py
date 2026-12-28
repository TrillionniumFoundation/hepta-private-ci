"""Offline checks for the rollover-flow research package. Run from this folder."""
import argparse
import shutil
import collections
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def run(*args, cwd=ROOT, capture=False):
    print("+", *args, flush=True)
    return subprocess.run(
        args, cwd=cwd, check=True, stdout=subprocess.PIPE if capture else None
    ).stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--proof", action="store_true", help="recompute integer enclosures")
    parser.add_argument("--depth", action="store_true", help="recompute the 1024-step experiment")
    parser.add_argument("--data", type=Path, help="R10 extracted input root")
    parser.add_argument("--runtime", type=Path, help="compiled hcsn_rollover example with --data")
    opt = parser.parse_args()
    if opt.runtime and not opt.data:
        parser.error("--runtime requires --data")
    assert __debug__, "run with Python assertions enabled"
    for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "BLIS_NUM_THREADS"):
        os.environ[key] = "1"
    py = [sys.executable, "-B"]
    for file in ROOT.rglob("*.py"):
        compile(file.read_bytes(), str(file), "exec")
    for md in ROOT.rglob("*.md"):
        for path in re.findall(r'\]\(([^ )#]+)\)', md.read_text()):
            if not path.startswith(("https:", "http:")) and "." in path and path.isascii() and chr(92) not in path:
                assert (md.parent/path).exists(), (md, path)
    with (ROOT/"audit/issues.csv").open() as f:
        issues = list(csv.reader(f))[1:]
        assert len(issues) == 54 == len(set(r[0] for r in issues))
        for row in issues:
            assert len(row) == 6 and row[4] != '上轮' and (ROOT/row[4]).is_file()
        print("Issue register", collections.Counter(r[3] for r in issues))
    run(*py, "audit/verify.py")
    run(*py, "bench/verify.py")
    run(*py, "bench/av.py", "--check")
    run(*py, "-m", "unittest", "-v", "test_local.py", cwd=ROOT/"editing")
    run(*py, "-m", "flow.check")
    for extra in ("refractory.check", "refractory.moment_check", "walls.check", "events.feedback", "moving.wave"):
        run(*py, "-m", extra)
    for extra in ("events.crossing", "orbit_fit.fit", "moving.launch"):
        run(*py, "-m", extra, "--summary")
    run(*py, "rewrite/verify.py")
    run(*py, "-m", "robust.circuits")
    run(*py, "-m", "native.check")
    run(*py, "-m", "native.relay_check")
    run(*py, "-m", "native.implicit_code")
    run(*py, "-m", "graded.scores")
    run(*py, "-m", "distributed.fit")
    run(*py, "-m", "distributed.compare")
    for name in ("distributed.mixed", "distributed.entropy", "onset.causal", "onset.margin",
                 "onset.deep", "onset.native", "charge.replay", "charge.pulse", "charge.stream",
                 "charge.integer", "charge.sparse_edit", "charge.edit_run", "charge.edit_clock",
                 "charge.address", "charge.geometry", "charge.omit", "charge.tied", "charge.salvage", "charge.adaptive",
                 "charge.wire"):
        run(*py, "-m", name)
    run(*py, "-m", "charge.stream", "--extended")
    run(*py, "-m", "solve.verify")
    run(*py, "-m", "entropy.check")
    for name in ("sequence.check","sequence.transfer","sequence.mixture","sequence.fresh_check","sequence.drift",
                 "sequence.panel_check","sequence.strata","sequence.repeat_check",
                 "sequence.quote_check","sequence.size_check",
                 "sequence.release","sequence.adjoint","sequence.memory","sequence.root_check","early.check",
                 "smoothing.check","directgate.check","write.lift"):
        run(*py, "-m", name)
    assert json.loads(run(*py, "-m", "hx_noise.receiver", capture=True)) == json.loads(
        (ROOT/"hx_noise/receiver.json").read_text())
    for package in ("joint", "sender", "sparse", "softgate", "panel"):
        run(*py, "-m", package+".check", *(["--inputs", str(opt.data.resolve())] if opt.data else []))
    assert json.loads(run(*py, "-m", "depth.certificate", capture=True)) == json.loads(
        (ROOT/"depth/certificate.json").read_text())
    run(*py,"-m","write.cascade")
    if opt.depth:
        with tempfile.TemporaryDirectory() as temp:
            run(*py, "-m", "depth.run", "--output", temp)
            for f in ("summary.csv","quality.csv","tree.csv","gradient.csv","ablation.csv","certificate.json"):
                assert (Path(temp)/f).read_bytes() == (ROOT/"depth"/f).read_bytes(), f
    if opt.proof:
        for name in ("charge.bound", "charge.return_bound", "charge.pair", "charge.restart_bound", "charge.prefix",
                     "reset.necessity",
                     "reset.plan_bound", "reset.plan", "reset.quick", "reset.smooth_plan"):
            run(*py, "-m", name)
        run(*py, "-m", "charge.adaptive", "--full")
        for extra in ("walls.check", "moving.wave"):
            run(*py, "-m", extra, "--full")
        for extra in ("orbit_fit.fit", "orbit_fit.design", "events.crossing", "moving.launch", "orbit_fit.lag"):
            run(*py, "-m", extra)
        run(*py, "-m", "charge.replay", "--probe")
        run(*py,"exit/check.py")
        run(*py,"-m","distributed.smoke")
        run(*py,"-m","distributed.entropy","--certificate")
        run(*py,"-m","distributed.mixed","--smoke")
        run(*py,"-m","distributed.convex",*([str(opt.data.resolve())] if opt.data else []))
        run(*py,"-m","onset.protocol")
        run(*py,"-m","onset.single",*([str(opt.data.resolve())] if opt.data else []))
        run(*py,"-m","onset.deep","--probe")
        run(*py,"-m","distributed.slope")
        run(*py,"-m","distributed.tight",*([str(opt.data.resolve())] if opt.data else []))
        run(*py,"-m","implicit.check")
        run(*py,"-m","implicit.tube")
        run(*py,"-m","implicit.finite")
        run(*py,"-m","implicit.cpu_root")
        run(*py,"-m","overwrite.certify")
        run(*py,"-m","overwrite.replay")
        for task in ("reset.certify", "reset.replay", "overwrite.observer", "overwrite.fast",
                     "graded.bound", "graded.refine", "graded.check", "graded.timing", "graded.rails"):
            run(*py, "-m", task)
        assert json.loads(run(*py,"-m","implicit.link",capture=True))==json.loads(
            (ROOT/"implicit/link.json").read_text())
        run(*py,"-m","identify.enclosure")
        with tempfile.TemporaryDirectory() as temp:
            for module in ("probe","quadratic","single","calibrate","check"):
                run(*py,"-m","identify."+module,"--out",temp)
            tables=list((ROOT/"identify").glob("*.csv"))
            assert len(tables)==8
            for table in tables:
                assert (Path(temp)/table.name).read_bytes()==table.read_bytes(),table.name
        for module in ("validate", "edit", "response", "sensitivity", "relay"):
            payload = json.loads(run(*py, "-m", "moving."+module, capture=True))
            assert payload

        with tempfile.TemporaryDirectory() as build:
            for folder,stem in (("theory","proof"), ("theory","fast"), ("hx_noise","noise"),
                                ("hx_noise","separation"), ("moving","domain"), ("moving","transport"),
                                ("moving","lock")):
                exe = str(Path(build)/stem)
                run("g++", "-O3", "-std=c++17", folder+"/"+stem+".cpp", "-lgmpxx", "-lgmp", "-o", exe)
                assert run(exe, capture=True) == (ROOT/folder/(stem+".jsonl")).read_bytes()
    if opt.data:
        data = str(opt.data.resolve())
        run(*py, "-m", "adaptive.check", data)
        results = json.loads(run(*py, "-m", "native.replay", data, capture=True))
        for key, record in json.loads((ROOT/"native/replay.json").read_text()).items():
            assert all(results[key][k] == v for k, v in record.items() if k != 'max_abs')
            assert results[key]['max_abs'] < 2e-12
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            for f in (ROOT/"update").glob("*.csv"):
                shutil.copy(f,out)
            run(*py,"-m","update.check",data,"--out",temp)
            protect=out/"protect"
            for module in ("study","refine"):
                run(*py,"-m","preserve."+module,data,"--out",str(protect))
            for f in ("actors.csv","paired.csv","refined.csv"):
                assert (protect/f).read_bytes()==(ROOT/"preserve"/f).read_bytes(), f
            if opt.proof:
                for name in ("*_lock.csv","alternate*.csv"):
                    for f in (ROOT/"solve").glob(name):
                        shutil.copy(f,out)
                run(*py,"-m","solve.reaudit",data,"--out",temp)
                run(*py,"-m","write.cascade",data)
                run(*py,"-m","graded.scores",data)
                run(*py,"-m","distributed.compare",data)
                for name in ("onset.causal", "onset.margin", "onset.deep", "distributed.mixed",
                             "charge.replay", "charge.pulse", "charge.stream", "charge.integer",
                             "charge.prefix", "charge.sparse_edit", "charge.edit_run", "charge.address", "charge.geometry",
                             "charge.omit", "charge.tied", "charge.salvage", "charge.adaptive",
                             "charge.wire"):
                    run(*py,"-m",name,data)
                run(*py, "-m", "charge.stream", data, "--extended")
                run(*py,"-m","distributed.fit",data)
                run(*py,"-m","distributed.fit",data,"--stable")
                with (out/"reaudit.csv").open() as f:
                    records=list(csv.DictReader(f))
                assert len(records)==45
                assert sum(int(r["passed"]) for r in records)==40
                assert all(not int(r["passed"]) or r["first_hit"]==r["solves"] for r in records)
            assert run(*py,"-m","write.lift",data,capture=True)==(ROOT/"write/results.csv").read_bytes()
        if opt.runtime:
            run(*py,"-m","onset.native",data,str(opt.runtime.resolve()))
            run(*py,"-m","runtime.memory",data,str(opt.runtime.resolve()))
            run(*py,"-m","runtime.memory",data,str(opt.runtime.resolve()),"--fast")
            run(*py,"-m","runtime.memory",data,str(opt.runtime.resolve()),"--planned")
            relay=json.loads(run(*py, "-m", "runtime.relay", str(opt.runtime.resolve()), capture=True))
            assert relay["pairs"]==28679 and relay["oscillator_pairs"]==24582

            actual=json.loads(run(*py, "-m", "runtime.replay", data, str(opt.runtime.resolve()), capture=True))
            expected=json.loads((ROOT/"runtime/replay.json").read_text())
            assert actual.keys()==expected.keys()
            for key,r in actual.items():
                assert r.pop("max_score_error") < 5e-7
                expected[key].pop("max_score_error")
                assert expected[key] == r
    print("Passed selected checks. Timed training, remote execution and HIA services are separate.")


if __name__ == "__main__":
    main()
