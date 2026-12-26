"""Cache the last-token states of the registered panel, never the answers as inputs."""

from pathlib import Path
import json
import sys
import numpy as np
import torch
from vocab_model import Backbone, digest, timer
from universal_output import OutputGeometry
from relation_data import Corpus, sha
from relation_select import dataset, EXPECTED
from relation_results import read
from relation_physical import inputs


def restore(folder, c, i):
    index = read(folder / "header.json")
    p = folder / f"row_{i:03d}.npz"
    assert index["dataset"] == EXPECTED and index["files"][p.name] == sha(p)
    with np.load(p, allow_pickle=False) as a:
        assert int(a["id"]) == c.records[i][0]
        x, v = torch.from_numpy(a["x"]), torch.from_numpy(a["v"])
    assert digest(v) == read("relation_physical.json")["rows"][i]["vector"]
    assert (
        x.shape == (16, 128)
        and v.shape == (128,)
        and x.dtype == v.dtype == torch.float32
    )
    return x, v


@torch.no_grad()
def run(small, path, out):
    torch.set_num_threads(1)
    out.mkdir(exist_ok=True)
    refs = [
        "projection_cache.py",
        "relation_data.py",
        "relation_physical.py",
        "relation_physical.json",
        "vocab_model.py",
        "universal_output.py",
    ]
    init = {}
    with timer(init, "setup"):
        c = Corpus(small, path)
        pool = dataset(path)
        m = Backbone(small)
        bank = OutputGeometry(m)
        replay = read("relation_physical.json")
        assert digest(bank.weight) == replay["model"]
    meta = dict(
        dataset=EXPECTED,
        sources={k: sha(k) for k in refs},
        model=replay["model"],
        torch=str(torch.__version__),
    )
    files = {}
    times = {}
    for i, rec in enumerate(c.records):
        dest = out / f"row_{i:03d}.npz"
        if not dest.exists():
            _, _, prompts = inputs(pool, rec)
            idx = (
                torch.arange(len(prompts)),
                torch.tensor([len(m.encode(p)) - 1 for p in prompts]),
            )
            state = []

            def save(module, args):
                state.append(args[0][idx].clone())

            clock = {}
            with timer(clock, "capture"):
                hook = m.norm.register_forward_pre_hook(save)
                try:
                    base = m.run(prompts, last_only=True)[-1]
                finally:
                    hook.remove()
                assert len(state) == 1 and torch.equal(base, m.head(m.norm(state[0])))
                assert torch.equal(base.argmax(1), torch.as_tensor(c.base[i]))
            with timer(clock, "solve"):
                v, summary = bank.solve(rec[2])
                assert summary["feasible"] and digest(v) == replay["rows"][i]["vector"]
            tmp = dest.with_suffix(".tmp.npz")
            np.savez_compressed(
                tmp,
                x=state[0].numpy(),
                v=v.numpy(),
                id=rec[0],
                timing=json.dumps(clock),
                pin=json.dumps(meta),
            )
            tmp.replace(dest)
        with np.load(dest, allow_pickle=False) as a:
            assert json.loads(str(a["pin"])) == meta and int(a["id"]) == rec[0]
            assert digest(torch.from_numpy(a["v"])) == replay["rows"][i]["vector"]
            for key, d in json.loads(str(a["timing"])).items():
                for k, b in d.items():
                    times.setdefault(key, {}).setdefault(k, 0.0)
                    times[key][k] += b
        files[dest.name] = sha(dest)
        if i % 32 == 0:
            print(i, times, flush=True)
    (out / "header.json").write_text(
        json.dumps(dict(**meta, files=files, clock={**init, **times}), allow_nan=False)
    )
    print(times, flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
