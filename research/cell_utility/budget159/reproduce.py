"""Exact input replay of the new E6 study. Temporary unpublished outputs stay local."""
import argparse
import gzip
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace

REV = '11384a64bf228797babdd9f87c954e6e14ba0f5c'
ROOT = 'research/wsp_continuation_20261225_e044/ls159'
CHECKPOINT = 'research/wsp_root_policy_edit_20261222_a467/confirmation_models/e6.json.gz'
INPUTS = {
    "PROTOCOL.json": "f273828a9245dfbf526289b8bf94b060e0664b7f11d61d88c7712f1baafdfeb9",
    "CANDIDATES_SEALED.json": "53ebbce47d218e9763f670469168bd39fcc79eb1bc2b68c8f790150c3742931c",
    "RESULT.public.json": "85c15762277247001305b0789fed75d0a1f396c62e701081341a98f024965e8e",
    "TEST_RANDOMNESS_AFTER_SEAL.json": "f9558bb300d99548b7613ac0e08f806e38a41d9fbf68972fd49207d9dbfc60a9",
    "TEST_PUBLICS.json": "8de3986e136a9cbff3c4a2e62ed5adc022594e65d712155bc7e65a7d5a39fa27",
}


def require(x, reason):
    if not x:
        raise ValueError(reason)


def read(folder, filename):
    return json.loads((folder/filename).read_bytes())


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def validate(source):
    require(__debug__, "leave upstream checks on")
    source = source.resolve()
    results = source/"results"
    for name, digest in INPUTS.items():
        require(sha256((results/name).read_bytes()).hexdigest()==digest, name)
    protocol = read(results, 'PROTOCOL.json')
    for name, row in protocol['sources'].items():
        data = (source/name).read_bytes()
        require(len(data)==row["bytes"] and sha256(data).hexdigest()==row["sha256"],name)
    # Only import the pinned definitions in a fresh process. Reject untracked Python siblings.
    require({str(x.relative_to(source)) for x in source.rglob("*.py")}==set(protocol["sources"]),
            "unexpected Python files")
    names = ("context","worlds","fit_core","risk_graph","risk_summary","policy")
    require(all(k not in sys.modules for k in names),"use a fresh interpreter")
    sys.path.insert(0,str(source))
    impl = module(source/'run.py','old_ls159')
    for name in names:
        location = Path(sys.modules[name].__file__).resolve().relative_to(source)
        require(str(location) in protocol['sources'],name)
    require(impl.np.__version__==protocol["runtime"]["numpy"],"NumPy version")
    return protocol, impl


def prepare(source, checkpoint, root):
    p, impl = validate(source)
    raw = checkpoint.read_bytes()
    require(impl.pin(raw)==p["checkpoint"],"wrong checkpoint")
    model = json.loads(gzip.decompress(raw))
    law = dict(raw=model.pop('nominal_raw'),n_grid=model['n_grid'])
    require(impl.save(root/'MODEL.private.json.gz', model)==p['model'],"model identity")
    require(impl.save(root/'EVALUATION_LAW.private.json',law)==p['evaluation_law'],"evaluation law")
    impl.save(root/'PROTOCOL.json',p)
    impl.train(root)
    return p, impl


def check(source, root, impl):
    results = source/"results"
    output = read(root,'CANDIDATES_SEALED.json')
    original = read(results,'CANDIDATES_SEALED.json')
    for name in ('PROTOCOL.json','TRAIN_PUBLICS.json','SELECTION_PUBLICS.json'):
        require((results/name).read_bytes()==(root/name).read_bytes(),name)
    exceptions = ['fit_CPU_seconds','total_CPU_seconds','fit_wall_seconds',
                  'total_wall_seconds','fit_details']
    matched = sorted(set(original)-set(exceptions))
    require(output.keys()==original.keys(),"fields differ")
    for name in matched:
        require(output[name]==original[name], name)
    for name,identity in original['candidate_files'].items():
        require(impl.pin((root/name).read_bytes())==identity,name)
    return matched,exceptions


def main(source,checkpoint,scratch):
    with tempfile.TemporaryDirectory(dir=scratch) as private:
        root = Path(private)
        p,impl = prepare(source,checkpoint,root)
        matched,exceptions = check(source,root,impl)
        results = source/"results"
        expected = read(results,'RESULT.public.json')
        test = root/'original'
        test.mkdir(mode=0o700)
        sealed = read(results,'CANDIDATES_SEALED.json')
        for name in ["MODEL.private.json.gz","EVALUATION_LAW.private.json","PROTOCOL.json",
                     *sealed["candidate_files"]]:
            shutil.copyfile(root/name,test/name)
        shutil.copyfile(results/'CANDIDATES_SEALED.json',test/'CANDIDATES_SEALED.json')
        published_seed = read(results,"TEST_RANDOMNESS_AFTER_SEAL.json")["seed"]
        # Reuse the disclosed draw, not a new blind trial. Never change os.urandom globally.
        calls = []
        def replay(n):
            require(not calls and n == 16,"unexpected seed request")
            calls.append(n)
            return published_seed.to_bytes(16,"big")
        impl.os = SimpleNamespace(fsync=os.fsync,urandom=replay)
        try:
            impl.evaluate(test,INPUTS['CANDIDATES_SEALED.json'])
        finally:
            impl.os = os
        require(calls == [16],"expected the test draw")
        for name in ("TEST_PUBLICS.json","TEST_RANDOMNESS_AFTER_SEAL.json"):
            require((test/name).read_bytes()==(results/name).read_bytes(),name)
        got = read(test,"RESULT.json")
        require(got["counts"]==expected["counts"]["test"],"state counts")
        n = 0
        for law,arms in expected["test_metrics"].items():
            for arm,metrics in arms.items():
                for key,record in metrics.items():
                    actual = got["metrics"][law][arm][key]
                    require(record=={k:actual[k] for k in record}, f"{law}/{arm}/{key}")
                    n += 1
        module(source/'statistics.py','old_bootstrap').main(test)
        stats = read(test,'STATISTICS.json')
        original = read(results,'STATISTICS.json')
        non_time = sorted(k for k in original if not k.endswith('_seconds'))
        require(all(stats[k]==original[k] for k in non_time),"paired bootstrap")
        return dict(revision=REV, checkpoint=p["checkpoint"], sources=len(p["sources"]),
                    train_fields_verified=matched,ignored=exceptions,selected=sealed['selected'],
                    original_publics_identical=True,tests_verified=n,counts=got['counts'],
                    bootstrap_fields=non_time,resamples=stats['resamples'],
                    fresh_trials=0,adoptions=0)


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument("source",type=Path)
    cli.add_argument("checkpoint",type=Path)
    cli.add_argument("out",type=Path)
    args = cli.parse_args()
    answer = main(args.source.resolve(),args.checkpoint,args.out.parent)
    with args.out.open('x') as f:
        print(json.dumps(answer,indent=2,sort_keys=True),file=f)
