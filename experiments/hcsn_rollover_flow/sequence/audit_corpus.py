"""Independent reconstruction of the public CPython window sets on the execution host."""
from pathlib import Path
import sysconfig
import sys
import hashlib
import json


def audit(groups, modules):
    root = Path(sysconfig.get_path("stdlib"))
    assert not set(modules).intersection(" ".join(groups).split())
    def raw(name):
        p = root / (name+".py")
        if not p.is_file():
            p = root/name/"__init__.py"
        if p.is_file():
            return p.read_bytes().replace(b'\r\n',b'\n')
        return b''
    def digest(rows):
        return [len(rows),hashlib.sha256(b"".join(rows)).hexdigest()]
    def windows(names,t):
        return list(dict.fromkeys(buf[i:i+t+1] for name in names.split() for buf in [raw(name)]
                                  for i in range(0,len(buf)-t,t)))
    out = dict(python=sys.version.split()[0],modules={})
    for t in (128,512):
        used = set()
        splits = []
        for group in groups:
            samples = [row for row in windows(group,t) if row not in used]
            splits.append(samples)
            used.update(samples)
        out[str(t)] = list(map(digest,splits))
        if t==128:
            earlier = set(splits[2])
            used.difference_update(earlier)
            for module in modules:
                block = windows(module,128)
                rows = [row for row in block if row not in used]
                assert not used.intersection(rows)
                out["modules"][module] = dict(digest=digest(rows),
                    removed=len(block)-len(rows),scored=len(rows)//24*24,
                    old_test_repeated=len(earlier.intersection(rows[:len(rows)//24*24])))
                used.update(rows)
    return out


if __name__=="__main__":
    # Emit a standalone standard-library script. Its output has no corpus bytes.
    import ast
    from sequence.replicate import MODULES
    path=Path(__file__)
    groups=next(ast.literal_eval(node.value) for node in ast.parse((path.parent/"byte.py").read_text()).body
                if isinstance(node,ast.Assign) and node.targets[0].id=="FILES")
    print(path.read_text().split('if __name__')[0])
    print(f"print(json.dumps(audit({groups!r},{MODULES!r}),indent=2))")
