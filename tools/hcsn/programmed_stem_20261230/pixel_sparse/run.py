"""Compile original and instrumented copies locally. Only the copy gains a test factory."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "pixel_cell"
SOURCE = [OLD / (n + ".java") for n in ("Eye", "Lens", "Lab", "Desktop")]
FILES = SOURCE + [HERE / p for p in ("PROTOCOL_ZH.md", "Sparse.java", "SparseSwing.java", "run.py")]
JAVA = ["java", "-Xmx192m", "-Djava.awt.headless=true"]
PKG = "lab.hepta.eye."
ARMS = "OLD DICT NO_EDIT SCRIPT FIXED FIXED_DICT EARLY EARLY_DICT TEN SINGLE".split()
BASE = 0x51CCE55
PRIOR = [701, 247709, 470191, 935727, 719459, 792431]
COLUMNS = ("n good wrong stores taps clears undo edits seen empty done reset falseDone "
           "probes completions readbacks scrubbed").split()
CHECKS = ("superseded repeated cancelled crossSession cancelAfterWrite replay "
          "closed staleCurrentToken malformed").split()
PAIRS = [("OLD", "DICT"), ("FIXED", "FIXED_DICT"), ("EARLY", "EARLY_DICT"),
         ("OLD", "SINGLE"), ("FIXED", "EARLY")]
GROUPS = dict(audit=8, fresh=8, prior=6, replay=1, overlay=8)
OVERLAYS = "first4 permanent reordered hidden occluded".split()


def hashes():
    return {p.relative_to(HERE.parent).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in FILES}


def copy_sources(base):
    desktop = (OLD / "Desktop.java").read_text()
    anchor = "    private Desktop() {"
    assert desktop.count(anchor) == 1
    (base / "Desktop.java").write_text(desktop.replace(anchor,
        "    static Desktop testCanvas() {return new Desktop();}\n" + anchor))
    lab = (OLD / "Lab.java").read_text()
    start = lab.index("    static int[] trial(")
    stop = lab.index("    static String suite(")
    body = lab[start:stop]
    body = body.replace("int[] trial(", "int[] trialSparse(").replace("Eye", "Sparse")
    check = ("        need(eye.reverse() && eye.state()==before);\n"
             "        need(eye.edits==0 || edited!=before);")
    assert body.count(check) == 1 and body.count(".hashCode()};") == 1
    body = body.replace(check,
        "        need(eye.terminal() && eye.scrubbed() && edited==before);\n"
        "        need(eye.edits==eye.readbacks && eye.reverse() && eye.state()==before);")
    body = body.replace(".hashCode()};", ".hashCode(),eye.probes,eye.completions,"
                        "eye.readbacks,eye.scrubbed()?1:0};")
    (base / "Lab.java").write_text(lab[:stop]+body+lab[stop:])
    return [*SOURCE[:2], base / "Lab.java", base / "Desktop.java", HERE / "Sparse.java",
            HERE / "SparseSwing.java"]


def compile_java(base, sources):
    subprocess.run(JAVA + ["-m", "jdk.compiler/com.sun.tools.javac.Main", "-source", "8",
                           "-target", "8", "-Xlint:all,-options", "-proc:none",
                           "-classpath", str(base), "-d", str(base), *map(str, sources)],
                   cwd=base, check=True)


def launch(base, cls, *args):
    return subprocess.check_output(JAVA + ["-cp", str(base), PKG + cls, *map(str, args)],
                                   cwd=base, text=True)


def seeds(digest):
    fresh = int.from_bytes(digest[:7], "big")
    replay = int.from_bytes(digest[7:11], "big") & 0x7fffffff
    heads = [BASE, fresh, *PRIOR, replay]
    all_sets = []
    for j, seed in enumerate(heads):
        offsets = [65537*r for r in range(8)] if j<2 else [1000*m for m in range(5)]
        vals = [seed+31*i+offset for i in range(8) for offset in offsets]
        assert len(vals) == len(set(vals))
        all_sets.extend(vals)
    assert len(all_sets)==len(set(all_sets))
    return {"audit": BASE, "fresh": fresh, "prior": PRIOR, "replay": replay}


def summarize(raw, suites):
    data, expected = {}, set()
    for group, rounds in GROUPS.items():
        conditions = [(1, 0, name) for name in OVERLAYS] if group == "overlay" else [
            (m, n, "raw") for m in range(5) for n in range(2)]
        for m, n, c in conditions:
            for r in range(rounds):
                for i in range(8):
                    expected.add((group, m, n, c, r, i))
    control, sessions = [], {a: [0]*len(CHECKS) for a in ARMS[4:8]}
    for line in raw.splitlines():
        if line.startswith("S\t"):
            control.append(json.loads(line[2:]))
            continue
        tag,g,m,n,c,r,i,a,seq,counts,checks = line.split("\t")
        key = g,int(m),int(n),c,int(r),int(i)
        assert tag=="T" and a in ARMS and a not in data.setdefault(key, {})
        v = json.loads(counts)
        assert len(v) == (12 if a in ARMS[:4] else 16)
        assert v[3] == len(seq) and v[10] == 1
        if checks!="-":
            assert g=="fresh" and int(m)==1 and int(n)==0 and len(checks)==len(CHECKS)
            for j, value in enumerate(checks):
                sessions[a][j] += int(value)
        data[key][a] = seq, v
    assert set(data)==expected and len(control)==len(suites)==3
    groups = {}
    for (g,m,n,c,r,i), byarm in data.items():
        assert list(byarm)==ARMS
        bucket = groups.setdefault(g, {}).setdefault(f"{m}_{n}_{c}",
            {"counts":{a:[0]*len(COLUMNS) for a in ARMS}, "taps":{a:Counter() for a in ARMS},
             "same":[0]*len(PAIRS), "saved_taps":Counter()})
        for a,(seq,v) in byarm.items():
            line = [1,*v[:11],v[9]-v[0],*(v[12:] if len(v)>12 else [0]*4)]
            assert len(line)==len(COLUMNS)
            for k,num in enumerate(line):
                bucket["counts"][a][k] += num
            bucket["taps"][a][len(seq)] += 1
        for k,(a,b) in enumerate(PAIRS):
            sa,va=byarm[a]
            sb,vb=byarm[b]
            same=sa==sb and va[:12]==vb[:12]
            if k in (1,2):
                same=same and va==vb
            bucket["same"][k]+=int(same)
        bucket["saved_taps"][len(byarm["FIXED"][0])-len(byarm["EARLY"][0])] += 1
    return {"schema":{"counts":COLUMNS,"same":PAIRS,"lifecycle":CHECKS},
            "groups":groups, "lifecycle":sessions, "n_trials":len(data)*len(ARMS),
            "suite_equal":[a==b for a,b in zip(suites,control)]}


def main():
    lock = (HERE / "FROZEN.json").read_bytes()
    digest = hashlib.sha256(lock).digest()
    assert hashes()==json.loads(lock)
    plan = seeds(digest)
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        original, new = (Path(tmp)/s for s in ("original", "new"))
        original.mkdir()
        new.mkdir()
        compile_java(original, SOURCE)
        compile_java(new, copy_sources(new))
        suites = [json.loads(launch(original, "Desktop", s, "full")) for s in [BASE,701,247709]]
        raw = launch(new, "SparseSwing", plan["fresh"], plan["replay"])
        result = summarize(raw, suites)
    assert hashes()==json.loads(lock)
    result.update(lock_sha256=digest.hex(), seeds=plan,
                  trace_sha256=hashlib.sha256(raw.encode()).hexdigest())
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__=="__main__":
    main()
