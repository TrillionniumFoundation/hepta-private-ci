"""CPU contact intervention. Score all price and lookup paths on the same weights."""

from pathlib import Path
from hashlib import sha256
import sys, json
import torch
import relation_net as net
from contact_contract import deployment
from soft_record import encode


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def first(z):
    return encode(z.argmax(1).numpy().astype("uint16"))


def train_one(payload, mode):
    assert (
        str(torch.__version__) == "2.14.1+cpu"
        and sha256(payload).hexdigest() == net.INPUT
    )
    torch.set_num_threads(1)
    item = json.loads(payload)[mode]
    q = net.matrix(item["queries"], "cpu")
    tables = deployment()
    tables_hash = {k: [net.digest(t) for t in pair] for k, pair in tables.items()}
    assert (
        tables_hash["legacy"]
        == json.loads(Path("relation_t4_meta.json").read_text())["tables"]
    )
    base = net.Model

    class Save(base):
        def __init__(self, *args):
            super().__init__(*args)
            saved.append(self)

    rows = []
    net.Model = Save
    try:
        for seed in net.SEEDS:
            for arm in ("phase", "plain"):
                for kind in ("legacy", "analytic"):
                    saved = []
                    r = net.train(item, seed, arm, 192, "cpu", tables[kind], False)
                    assert len(saved) == 1
                    model = saved.pop()
                    with torch.no_grad():
                        exact = model(q, True)
                        source = net.digest(
                            torch.cat([v.flatten() for v in model.parameters()])
                        )
                        panel = {}
                        for k, table in tables.items():
                            model.tables = table
                            scores = model(q)
                            change = (
                                (scores.argmax(1) != exact.argmax(1))
                                .nonzero()
                                .flatten()
                                .tolist()
                            )
                            err = float((scores - exact).abs().max())
                            if k == kind:
                                assert (
                                    scores.argmax(1).tolist() == r["first"]
                                    and len(change) == r["physical"]["changed"]
                                    and err == r["physical"]["max_gap"]
                                )
                            panel[k] = dict(
                                first=first(scores),
                                digest=net.digest(scores),
                                changed=change,
                                gap=err,
                            )
                        assert panel["analytic"] == panel["two_cells"]
                        rows.append(
                            dict(
                                seed=seed,
                                arm=arm,
                                kind=kind,
                                stream=r["stream"],
                                seconds=r["train"],
                                loss=r["history"],
                                weight=source,
                                physical=first(exact),
                                truth=net.digest(exact),
                                panel=panel,
                            )
                        )
                        print(
                            mode,
                            seed,
                            arm,
                            kind,
                            panel["legacy"]["gap"],
                            panel["analytic"]["gap"],
                            len(panel["legacy"]["changed"]),
                            len(panel["analytic"]["changed"]),
                            flush=True,
                        )
    finally:
        net.Model = base
    deps = [
        "contact_contract.py",
        "contact_retrain.py",
        "relation_net.py",
        "contract_table.py",
        "amount_pair.py",
        "abandonment.py",
        "../quotes.py",
        "soft_record.py",
        "relation_t4_meta.json",
    ]
    return dict(
        source={f: digest(f) for f in deps},
        mode=mode,
        torch=str(torch.__version__),
        input=net.INPUT,
        tables=tables_hash,
        steps=192,
        records=rows,
    )


if __name__ == "__main__":
    target = Path(sys.argv[3])
    if target.exists():
        raise FileExistsError(target)
    data = train_one(Path(sys.argv[1]).read_bytes(), sys.argv[2])
    target.write_text(json.dumps(data, separators=(",", ":"), allow_nan=False) + "\n")
