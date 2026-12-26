"""Recreate the numeric checks at a later main snapshot with no product installation."""
from collections import Counter
from hashlib import sha1, sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
PIN = "f18f3635228b79e35f3406f5dd4fa98581dc9a39"
ROOT = "research/wsp_continuation_20261226_e044"
MANIFEST = "a9b85320687dac3b9c147bea14ac1c06b69052320fcbea2e81994ee0331824f3"


def check(ok):
    if not ok:
        raise ValueError("unexpected qualification result or input")


def run(wd, script):
    p = subprocess.run([sys.executable, "-I", "-B", script], cwd=wd,
                       capture_output=True, timeout=55, check=True)
    return json.loads(p.stdout)


def reproduce(snapshot, networks, tmp):
    listing = (HERE/"main_delta_files.json").read_bytes()
    check(sha256(listing).hexdigest() == MANIFEST)
    paths = json.loads(listing)
    check(len(set(p for p,_,_ in paths)) == len(paths) == 42)
    summary = Counter()
    for p,h,status in paths:
        check(status == "added" and p.startswith(ROOT+"/") and ".." not in Path(p).parts)
        b = (snapshot/p).read_bytes()
        check(sha1(b"blob %d\0"%len(b)+b).hexdigest() == h)
        dst = tmp/p
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes(b)
        summary[dst.suffix or "license"] += 1
    base = tmp/ROOT
    math = base/"root_theory"
    safe = run(math,"verify_safe_improvement.py")
    check(safe == json.loads((math/"EXACT_QUALIFICATION.json").read_bytes()))
    dual = run(math,"verify_hinge_dual.py")
    official = json.loads((math/"HINGE_DUAL_QUALIFICATION.json").read_bytes())
    for key in ("cpu_seconds","wall_seconds","max_rss_kib","python"):
        dual.pop(key)
        official.pop(key)
    check(dual == official and safe["result"] == dual["result"] == "PASS")
    loop = base/"literature/looped_prefill"
    protocol = json.loads((loop/"PROTOCOL.json").read_bytes())
    for stem in ("checker","hanoi","parity"):
        f = stem+".npz"
        key = "upstream/new/weights/networks/"+f
        pin = protocol["files"][key]
        raw = (networks/f).read_bytes()
        check(len(raw) == pin["bytes"] and sha256(raw).hexdigest() == pin["sha256"])
        (loop/key).write_bytes(raw)
    r = run(loop,"run_qualification.py")
    check(r["status"] == "PASS" and r["receipt"]["source_pins_verified_before_numpy_import"])
    ours = json.loads((loop/"RESULT.json").read_bytes())
    prior = json.loads((loop/"RESULT.public.json").read_bytes())
    for k in ("runtime","receipt"):
        ours.pop(k)
        prior.pop(k)
    check(ours == prior)
    cases = ours["generic_runs"]
    check(all(case["all_generated_ids_equal"] for case in cases))
    check(all(test["rejected"] for test in ours["helpers"]["invalid_inputs"]))
    return dict(commit=PIN, manifest=MANIFEST, files=summary, safe=safe["exhaustive"],
                dual_checked=dual["exhaustive_primal_dual_pairs"],
                tight=sorted(dual["exact_tight_examples"]), cases=len(cases),
                generations=sum(len(x["runs"]) for x in cases),
                identical_logits=sum(v["logits_vs_old"]["bitwise_equal"] for x in cases for v in x["runs"]),
                helpers=len(ours["helpers"]["cases"]), rejected=len(ours["helpers"]["invalid_inputs"]),
                training_runs=ours["training_runs"], new_models=safe["new_models"],
                new_worlds=safe["new_worlds"], actor_calls=ours["Hepta_Actor_calls"])


if __name__ == "__main__":
    with TemporaryDirectory() as d:
        print(json.dumps(reproduce(Path(sys.argv[1]),Path(sys.argv[2]),Path(d)),
                         indent=2,sort_keys=True))
