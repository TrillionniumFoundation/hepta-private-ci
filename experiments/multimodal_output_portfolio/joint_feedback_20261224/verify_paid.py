"""Public evidence for real reads, matched clocks, reload coverage and offer revaluation."""
from verify_spoken import read, sources, require
from paid_reader import ROW


def verify():
    export, inputs, execution, score = [read("paid-"+key+".json") for key in
                                         ("export", "inputs", "execution", "score")]
    reference = read("tree-exit-evaluation.json")
    for r in (export, inputs, execution, score, reference):
        sources(r)
    require(ROW.size == export["row_bytes"] == 792 and
            export["ledger"] == read("tree-ledger.json")["train"]["book"])
    n = 0
    lazy = [0, 0, 0.]
    eager = [0, 0, 0.]
    require(len(export["policies"]) == 24)
    for name, panel in reference["panels"].items():
        supply = inputs["groups"][name]
        require(supply["n"] == panel["n"] and supply["bytes"] == 4*supply["n"])
        z = score["groups"][name]
        count = 0
        positions = 0
        for keys, m, tests in zip(export["policies"], panel["models"], execution["groups"][name], strict=True):
            require(len(keys) == 6 and set(keys) == set(m) == set(tests))
            for k, record in tests.items():
                require(keys[k]["bytes"] == ROW.size*keys[k]["nodes"] and keys[k]["nodes"] <= 420)
                a = record["delivered"]
                require(a == m[k]["delivered"] and len(record["trace"]) == 64)
                positions += sum((j+1)*v for j, v in enumerate(m[k]["voluntary"]))
                count += sum(a)
                requested = sum((j+1)*v for j, v in enumerate(a))
                require(record["lazy"][:2] == [requested]*2 and
                        record["eager"][:2] == [sum(a), 4*sum(a)])
                for mode, total in (("eager", eager), ("lazy", lazy)):
                    for j, x in enumerate(record[mode]):
                        require(x > 0)
                        total[j] += x
        require(count == z["deliveries"] == supply["n"]*24*6*4 and z["positions"] == positions
                and len(z["errors"]) == 11 and max(z["errors"]) < 1.e-8)
        n += count
    c = execution["cold"]
    require(0 < c["checkpoints"] <= 144 and c["checkpoints"] <= c["reads"] <= c["checkpoints"]*3
            and c["refused"] == c["checkpoints"]*4)
    print("deliveries", n, "eager", eager, "lazy", lazy, "cold", c)


if __name__ == "__main__":
    verify()
