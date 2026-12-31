"""Re-vote sealed readouts, then seal new synthetic predictions. No truth file input."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys

for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key] = "1"
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[2])]
import numpy as np
from scipy.signal import resample_poly
from meta_source import SourceSet, need
import kcycle_cases as cases
import openmic_panel as panel
from openmic_filter import Gate, HEADS, BAD


def pcm(x):
    need(x.ndim == 1 and np.isfinite(x).all(), "samples")
    return np.rint(x).clip(-32768,32767).astype("<i2").tobytes()


def down(raw):
    return resample_poly(np.frombuffer(raw,dtype="<i2").astype("f8"),1,2)


def write(path, obj):
    with path.open("x") as f:
        json.dump(obj,f,separators=(",",":"),sort_keys=True,allow_nan=False)
        f.write("\n")


def run(vm, root, readout, out):
    check = panel.probe()
    need(check["ready"], "fixture voices")
    source = SourceSet(vm)
    source.bind()
    # The full duet_eval also imports unrelated vision evaluation modules.
    import duet_source, receipt_audio, vowel_cell, io, ast, types
    from scipy.io import wavfile
    src=(HERE/'duet_eval.py').read_bytes()
    need(sha256(src).hexdigest()=='3d2747a88447b2ad1bd8d2a62e40a574362c0cfbc775692d07a28011e7c16e0b','duet source')
    tree=ast.parse(src)
    tree.body=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in ('decode','read_audio')]
    env=dict(np=np,wavfile=wavfile,resample_poly=resample_poly,io=io,vowel_cell=vowel_cell,digest=lambda b:sha256(b).hexdigest())
    exec(compile(tree,'duet_eval.py','exec'),env)
    duet_eval=types.SimpleNamespace(decode=env['decode'],read_audio=env['read_audio'])
    data = cases.load(readout)
    need(set(data) == {"model","clock","routes","image","audio","other"}
         and data["model"] == cases.MODEL and cases.digest(data["clock"]) == cases.digest(cases.CLOCK)
         and cases.digest(data["routes"]) == cases.digest(cases.routes()), "readout")
    for key, n in (("image",2007),("audio",600),("other",8)):
        need(len(data[key]) == n and all(type(p) is list and len(p) == 2 and
             all(type(t) is int and -1 <= t <= 9 for t in p) for p in data[key]), "proposals")
    pins = cases.load(HERE/"duet_results.json")["meta"]["columns_sha256"]
    columns = ("edited","plain_dp_static")
    for j, key in enumerate(columns):
        raw = np.array(data["audio"],"i1")[:,j].tobytes()
        need(sha256(raw).hexdigest() == pins[key], "audio proposal pin")
    out.mkdir(mode=0o700,exist_ok=False)
    clips = []
    for oid, _, n in duet_source.catalog(root):
        data48 = duet_source.verify((root/(oid+".wav")).read_bytes(),oid,n)
        clips.append(pcm(duet_eval.decode(data48)))
    ids = [sha256(x).hexdigest() for x in clips]
    need(len(set(ids)) == len(ids) == 600, "duplicate old waveform")
    perm = sorted(range(600),key=ids.__getitem__)
    folds = [perm[i::5] for i in range(5)]
    trace = sha256()
    evidence = dict(calls=0,ticks=0,program=None)

    def predict(gate, sample):
        q, keep, r = gate.vote(sample)
        evidence["calls"] += 1
        evidence["ticks"] += r["steps"]
        need(evidence["program"] in (None,r["program_sha256"]), "graph")
        evidence["program"] = r["program_sha256"]
        trace.update(bytes.fromhex(r["input_sha256"]))
        return [sha256(sample).hexdigest(), q, keep]

    def classify(gate, raw):
        x = down(raw)
        row = predict(gate,pcm(x))
        need(row[1][0] < BAD, "synthetic descriptor")
        v, binding = duet_eval.read_audio(x)
        need(binding != "invalid", "synthetic classifier")
        return [*row, [v[k] for k in columns], binding]

    old, cuts, memory = [None]*600, [], []
    for i in range(5):
        held, cal = folds[i], folds[(i+1)%5]
        train = [j for j in perm if j not in held and j not in cal]
        gate = Gate([clips[j] for j in train], [clips[j] for j in cal])
        cuts.append(gate.cut)
        memory.append(sha256(gate.bank.astype("<f8").tobytes()).hexdigest())
        for j in held:
            need(old[j] is None, "duplicate held")
            old[j] = predict(gate, clips[j])
        if i == 0:
            frozen = gate
    need(all(old), "incomplete")
    neg = [classify(frozen,receipt_audio._synthesize(w,"slt")) for w in receipt_audio.NEGATIVES]
    need([z[3] for z in neg] == data["other"], "old control binding")
    bad = [b"",b"\0"*8192,b"\0"*8193,b"\xff\x7f"*4000,b"\0"*128002]
    for x in bad:
        row = predict(frozen,x)
        need(row[1] == (BAD,)*4 and not any(row[2]), "invalid pass")
    fresh = [[classify(frozen,panel.synth(v,w)) for w in panel.WORDS] for v in panel.VOICES]
    need(not set(ids).intersection(z[0] for t in [neg,*fresh] for z in t), "support overlap")
    evidence.update(inputs=trace.hexdigest(),loaded=len(source.check()))
    bundle = dict(schema="openmic.v1", source=cases.digest(data), heads=HEADS,
                  old=old, neg=neg, fresh=fresh, cut=cuts, bank=memory,
                  vm=evidence, voices=check, invalid=len(bad))
    write(out/"predictions.json",bundle)
    for i,name in enumerate(HEADS):
        def mask(key, records):
            return [p if r[2][i] else [-1,-1] for p,r in zip(data[key],records,strict=True)]
        filtered = dict(data,audio=mask("audio",old),other=mask("other",neg))
        write(out/(name+".json"),filtered)
    return dict(predictions=cases.digest(bundle),vm=evidence,bank=memory,cut=cuts,voices=check)


if __name__ == "__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True))
