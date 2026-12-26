"""Generate language readouts for inferred tuples missing from the 64-design bank."""
from pathlib import Path
from language import infer,parse,json
ROOT=Path(__file__).resolve().parent


def missing():
    known={tuple(row["scene"]) for row in map(json.loads,(ROOT/"captions.jsonl").read_text().splitlines()[1:])}
    needed={tuple(row["inferred"]) for row in json.loads((ROOT/"cases.json").read_text())}
    return sorted(needed-known)


if __name__=="__main__":
    for scene in missing():
        reply=infer(scene)
        print(json.dumps(dict(scene=scene,**reply)),flush=True)
