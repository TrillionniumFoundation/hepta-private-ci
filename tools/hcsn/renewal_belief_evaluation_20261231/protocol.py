"""Prespecified independent mirror-pair looks; no candidate parameter selection."""
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np

SEED_BASE = 111231000
LOOKS = (128, 512, 2048)
ALPHA = .05
BOUNDS_PER_LOOK = 13
DELTA = ALPHA/(len(LOOKS)*BOUNDS_PER_LOOK)
BASE_COMMIT = "589c5815f21d8612d0dcc931cd27a98addd58649"
BASE_ID = "ed3bb0b61218862191b93a6acf3ee8ca1be8c317f562a506d4e26d4d94ee9dff"
RENEWAL_ID = "000829559df5673eea5eebc0fc482990b0447592533b649b8c321d11180b646a"
RENEWAL_ARTIFACT_SHA = "b4439dd4cbd682358ca20cc799e58259cf57402f86ce5ec093e192a81559fb9e"
RENEWAL_FREEZE_SHA = "bdfcedc4a9b715d9ea4f7e2f25af88f3b87b624a536e7a3d28f704bf60bd5277"
FAST_ARTIFACT_SHA = "2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187"
INPUT_KEYS = ("family", "pair", "seed", "mirror", "label", "observations")
ACTORS = ("base", "renewal", "hcsn_fast")
SCENARIOS = (
    ("static_iid", ((64, .65, 0.),), ()),
    ("markov_iid", ((64, .8, .125),), ()),
    ("forced_iid", ((64, .8, 0.),), (48,)),
    ("static_long_shift", ((128, .6, 0.),), ()),
    ("markov_high_hazard", ((64, .8, .25),), ()),
    ("double_switch", ((96, .8, 0.),), (32, 80)),
    ("regime_static_to_markov", ((128, .8, 0.), (256, .8, .25)), ()),
    ("regime_markov_to_static", ((128, .8, .25), (256, .8, 0.)), ()),
    ("regime_reliability_drop", ((128, .9, .1), (256, .6, .1)), ()),
    ("regime_multiple", ((64, .9, 0.), (128, .6, .3),
                        (192, .75, .02), (256, .9, .1)), ()),
)


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def input_sha(row):
    return sha(canonical({k:row[k] for k in INPUT_KEYS}))


def write_json(path, value):
    with Path(path).open("x",encoding="utf-8") as stream:
        json.dump(value,stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write("\n")


def histories(group, start=0, stop=LOOKS[-1]):
    if type(group) is not int or not 0 <= group < len(SCENARIOS):
        raise ValueError("declared family index required")
    if type(start) is not int or type(stop) is not int or not 0 <= start < stop <= LOOKS[-1]:
        raise ValueError("bounded prespecified pair interval required")
    name, phases, switches = SCENARIOS[group]
    length = phases[-1][0]
    for pair in range(start, stop):
        seed = SEED_BASE+group*100000+pair
        rng = np.random.Generator(np.random.PCG64(seed))
        flip, correct = rng.random(length), rng.random(length)
        truth, observations = np.ones(length,dtype=int), np.ones(length,dtype=int)
        phase = 0
        for index in range(length):
            while index >= phases[phase][0]:phase += 1
            _, reliability, hazard = phases[phase]
            if index:
                changed = index in switches or flip[index] < hazard
                truth[index] = -truth[index-1] if changed else truth[index-1]
            observations[index] = truth[index]*(1 if correct[index] < reliability else -1)
        for mirror in (1,-1):
            yield dict(family=name,pair=pair,seed=seed,mirror=mirror,label=int(mirror*truth[-1]),
                observations="".join("+" if x*mirror == 1 else "-" for x in observations))


def validate_baseline(root):
    root=Path(root).resolve(strict=True)
    manifest=json.loads((root/"BASELINE_FILES.json").read_text())
    if manifest["commit"] != BASE_COMMIT or len(manifest["files"]) != 102:
        raise ValueError("historical source manifest mismatch")
    for name, expected in manifest["files"].items():
        if sha((root/name).read_bytes()) != expected:raise ValueError("historical source changed: "+name)
    for name in ("tools/__init__.py","tools/hcsn/__init__.py"):
        if (root/name).read_bytes() != b"":raise ValueError("undeclared local import marker")
    return manifest


def source_hashes(root):
    root=Path(root)
    package=Path(__file__).resolve().parent
    paths=list(package.glob("*.py"))
    paths += list((root/"tools/hcsn/renewal_belief_20261231").glob("*.py"))
    paths.append(root/"tools/hcsn/numeric_belief_20261231/model.py")
    return {str(p.relative_to(root)):sha(p.read_bytes()) for p in sorted(paths)}


def declared_segments():
    return tuple(zip((0,)+LOOKS[:-1],LOOKS))


def input_filename(name,start,stop):
    return "INPUTS_%s_p%04d_%04d.jsonl.gz"%(name,start,stop)


def input_rows(panel, protocol, group, start, stop):
    if (type(group) is not int or not 0 <= group < len(SCENARIOS)
            or type(start) is not int or type(stop) is not int
            or not 0 <= start < stop <= LOOKS[-1]):
        raise ValueError("declared finite family and interval required")
    name=SCENARIOS[group][0]
    segments=protocol["inputs"][name]["segments"]
    if len(segments) != len(LOOKS):raise ValueError("all three frozen segments required")
    result=[]
    for item,(left,right) in zip(segments,declared_segments()):
        if (item["start"] != left or item["stop"] != right
                or item["file"] != input_filename(name,left,right)
                or item["records"] != 2*(right-left)):
            raise ValueError("frozen segment declaration changed")
        if right <= start or left >= stop:continue
        path=Path(panel)/item["file"]
        if sha(path.read_bytes()) != item["sha256"]:raise ValueError("frozen input bytes changed")
        rows=[]
        with gzip.open(path,"rt") as stream:
            for line in stream:rows.append(json.loads(line))
        if len(rows) != 2*(right-left):raise ValueError("missing complete frozen segment")
        for offset,row in enumerate(rows):
            if (set(row) != set(INPUT_KEYS) or row["family"] != name
                    or type(row["pair"]) is not int or row["pair"] != left+offset//2
                    or type(row["mirror"]) is not int or row["mirror"] != (1 if offset%2 == 0 else -1)
                    or type(row["seed"]) is not int or row["seed"] != SEED_BASE+group*100000+row["pair"]
                    or type(row["label"]) is not int or row["label"] not in (-1,1)
                    or not isinstance(row["observations"],str)
                    or len(row["observations"]) != SCENARIOS[group][1][-1][0]
                    or set(row["observations"])-{"+","-"}):
                raise ValueError("frozen generator row changed")
            if start <= row["pair"] < stop:result.append(row)
    if len(result) != 2*(stop-start):raise ValueError("missing requested frozen input rows")
    for offset,row in enumerate(result):
        if row["pair"] != start+offset//2 or row["mirror"] != (1 if offset%2 == 0 else -1):
            raise ValueError("frozen input order changed")
    return result


def expected_calls(n):
    return dict(base_forward=n,renewal_forward=n,base_forecast=n,renewal_forecast=n,
        renewal_embedded_base_forward=n,renewal_embedded_base_forecast=n,
        renewal_component_forward=n,renewal_component_forecast=n,hcsn_fast_forward=n+1)
