"""Re-fit sealed candidates before independent evaluation. Never tune on fresh results."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import argparse
import tempfile
import time
from ..measure import LAWS, bootstrap, passes
from ..reproduce import read, require
from .train import canonical, HERE, lock, TAGS, variants


def measure(payload,receipt,source,root,seed):
    impl,data,model,menu = payload
    ctx,actor,_,enum = data
    w = impl.w
    extra = read(root,"EVALUATION_LAW.private.json")
    independent = impl.context.load_independent(extra["raw"],extra["n_grid"])
    names = set(receipt["selected"].values()) | set(receipt["unconstrained"].values())
    names |= {"e6","direct_uniform_0_100","adam_uniform_0_100","bias_0"}
    names = sorted({k.removesuffix("_cut") for k in names})
    outputs = {law:{name+tag:[] for name in names for tag in TAGS} for law in LAWS}
    public = w.sample(seed,64,"priced_fresh")
    prior = sum([read(source/"results",s+"_PUBLICS.json") for s in ("TRAIN","SELECTION","TEST")],[])
    prior += w.sample(int((HERE.parent/"seed.txt").read_text(),16),64,"fresh")
    def keys(rows):
        return {impl.context.canonical({k:v for k,v in r.items() if k!="id"}) for r in rows}
    overlap = len(keys(public)&keys(prior))
    counts = Counter()
    identity = sha256()
    for row in public:
        world = w.prepare(*data,row,model,F(1),counts,teacher=False)
        policies = {}
        for name in names:
            for tag,actions in zip(TAGS,variants(w,world,menu[name]),strict=True):
                policies[name+tag]=actions
                identity.update(len(actions).to_bytes(4,"big")+actions)
        _,law,post,_ = w.graph(ctx,actor,independent,enum,row,model,world["states"])
        for key,evaluation in zip(LAWS,(None,(law,post)),strict=True):
            seen = {}
            for label,actions in policies.items():
                if actions not in seen:
                    seen[actions] = w.evaluate(world,actions,evaluation)
                outputs[key][label].append(seen[actions])
        print("world",counts["worlds_prepared"],flush=True)
    result = {}
    for law,groups in outputs.items():
        exact = {k:w.pool(v,F(1)) for k,v in groups.items()}
        table = {}
        for name,item in exact.items():
            tests = {}
            for against in (("e6","e6_cut") if name.endswith("_cut") else ("e6",)):
                gates = passes(item,exact[against])
                tests[against] = dict(gates=gates,passed=all(gates.values()),
                                      interval=bootstrap(groups[against],groups[name]))
            table[name] = dict(point={k:float(v) for k,v in item.items()},against=tests)
        result[law] = table
    chosen = receipt["selected"]["direct"]
    passed = all(table[chosen]["against"]["e6"]["passed"] for table in result.values())
    return dict(lock_sha256=sha256(canonical(receipt)).hexdigest(),seed_hex=f"{seed:032x}",
                unique=len(keys(public)),overlap_prior=overlap,counts=dict(counts),
                actions=identity.hexdigest(),primary=chosen,primary_pass=passed,
                laws=result,adoptions=0,new_users=0)


if __name__=="__main__":
    cli = argparse.ArgumentParser()
    for field in ("source","checkpoint","out"):
        cli.add_argument(field,type=Path)
    args = cli.parse_args()
    args.out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(dir=args.out) as d:
        root = Path(d)
        receipt,cpu,payload = lock(args.source.resolve(),args.checkpoint,root)
        require(canonical(receipt)==(HERE/"sealed.json").read_bytes(),"changed fit")
        seed = bytes.fromhex((HERE/"seed.txt").read_text().strip())
        require(len(seed)==16,"seed")
        start = time.process_time()
        report = measure(payload,receipt,args.source,root,int.from_bytes(seed,"big"))
        cpu["evaluate"] = time.process_time()-start
    (args.out/"results.json").write_bytes(canonical(report))
    (args.out/"timing.json").write_bytes(canonical(cpu))
