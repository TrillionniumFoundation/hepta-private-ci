"""Avoid loading an unrelated classifier during time-series-only runs."""
from hashlib import sha256
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory


def execute():
    base=Path(__file__).resolve().parent
    engine=(base/"panels.py").read_bytes()
    if sha256(engine).hexdigest()!="5a60970b088cf10d0a833b1a6791484c1fe3af97c9a64bb43c55d2023e563ce7":
        raise ValueError("panel source")
    imports="import sklearn\nfrom sklearn import datasets\n"
    later="    import sklearn\n    from sklearn import datasets\n"
    code=engine.decode().replace(imports,"").replace("def main(cpu):\n","def main(cpu):\n"+later)
    if code.count(later)!=1 or imports in code:
        raise ValueError("local import")
    entry=sys.argv[1]
    if entry not in ("menu_score.py","menu_rules.py","menu_fit.py","menu_grid.py","menu_verify.py"):
        raise ValueError("time series only")
    with TemporaryDirectory() as tmp:
        (Path(tmp)/"panels.py").write_text(code)
        sys.path.insert(0,tmp)
        sys.argv=sys.argv[1:]
        runpy.run_path(str(base/entry),run_name="__main__")


if __name__=="__main__":
    execute()
