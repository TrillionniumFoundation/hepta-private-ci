"""Load exact frozen offline checkers only when explicitly requested."""
import importlib.util
import pathlib
import sys
from bindings import require, read, sha

PINS = {
    "a2_retained_checker": ("a2/verify.py", "ea09018164fb2427ffa2aae1f75d33bc12ba457c2d8e672a48c9cd724f565912"),
    "wire": ("a1/wire.py", "379f97ae0756a80f2addc1e6144e332e0466b06089826e272c8321e9389b6ebd"),
    "exact_learning": ("core/exact_learning.py", "f0d43b5f8f5b0da7859a6cfdb1bb1b704f3c549b1661b34e5807f3f5c7376011"),
    "dependency_guard": ("baseline/dependency_guard.py", "c9ec97b0aaf223b41e68d5d9f474c0a5ab4ce275397a8c3e66dbc0269e40c824"),
    "baseline_common": ("baseline/baseline_common.py", "2a9830f9020b0bac9f9fcacc25eaa239a607a860742ff2feb9b343994e708914"),
    "reverse_mode": ("baseline/reverse_mode.py", "84cb386fd6163193937dcce29e66a3484482d3191d71c3c2f0e0775d37797405"),
    "box_lsq": ("baseline/box_lsq.py", "5a59b0f29dd233d9e9ff2b9c40601841427937fcd7cdc7a04946621828f9ed66"),
    "exact_metrics": ("chain/exact_metrics.py", "9fc9329c5ea93da762056f4449731c2516bfb1ec041bd40a7715bdc099354441"),
    "chain_records": ("chain/chain_records.py", "19963ef259f69c923ed4c6cc4527092b624e0d31b7e64eedfb1dd7bf4ed6c9c8"),
    "chain_ledger": ("chain/chain_ledger.py", "6c7f94cb2c3f922899ede3c73e6afb5e3a534506c5ddb2c926ece693e47d8d94"),
    "ledger_schema": ("cost/ledger_schema.py", "0bb4a45779632453e0ababf28f458ce3e97ece3f8f4fd95d032396b0cce0d89e"),
    "cost_ledger": ("cost/cost_ledger.py", "50a11e01b34483f9d042b75f184c4a72fd991d59e786dbc0aa99ddb17c962b9b"),
}
LOADED = {}

def load_references(root):
    root = pathlib.Path(root).resolve()
    for name, (relative, expected) in PINS.items():
        path = root / relative
        require(sha(read(path, 65536)) == expected, "exact frozen dependency: " + name)
        if name in sys.modules:
            prior = sys.modules[name]
            require(LOADED.get(name) is prior and pathlib.Path(prior.__file__) == path,
                    "foreign same-name checker module")
            continue
        spec = importlib.util.spec_from_file_location(name, path)
        require(spec is not None and spec.loader is not None, "offline checker import spec")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            del sys.modules[name]
            raise
        LOADED[name] = module
    return dict(LOADED)
