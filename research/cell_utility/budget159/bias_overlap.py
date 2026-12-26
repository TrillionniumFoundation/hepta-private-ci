"""Regenerate both disclosed world streams, including v5 whose draws lack saved arrays."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
from .replay_v3 import verify
from .reproduce import read,require
from .writeback.study import check_prior

HERE = Path(__file__).parent


def bias_worlds(impl,root,version):
    folder = root/("bias3_v"+version)
    p = read(folder,"PROTOCOL.json")
    seed = read(folder/"results","TEST_RANDOMNESS_AFTER_SEAL.json")["seed"]
    expected = read(HERE,"reproduced_bias"+version+".json")
    items = []
    for kind,n,key in (("selection",16,p["selection_seed"]),("test",64,seed)):
        group = impl.w.sample(key,n,kind+"-bias3-v"+version)
        raw = (json.dumps(group,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        require(sha256(raw).hexdigest()==expected[kind],"reconstructed public stream")
        items.extend(group)
    return items


def known(impl,root):
    def sample(dir_name,n,label):
        return impl.w.sample(int((HERE/dir_name/"seed.txt").read_text(),16),n,label)
    return dict(bias4=bias_worlds(impl,root,"4"),bias5=bias_worlds(impl,root,"5"),
                writeback=sample("writeback",128,"writing"),order=sample("order",128,"writing"),
                active=sample("active",256,"active"))


def keys(impl,items):
    return {impl.context.canonical({k:v for k,v in d.items() if k!="id"}) for d in items}


def run(src,v2,v3,root,work):
    _,impl = verify(v3,work/"src")
    groups = known(impl,root)
    combined = sum(groups.values(),[])
    common = check_prior(impl,src,v2,v3,combined)
    counts = {k:len(keys(impl,v)) for k,v in groups.items()}
    intersections = {key+"-"+other:len(keys(impl,rows)&keys(impl,groups[other]))
                     for key,rows in groups.items() for other in groups if key<other}
    return dict(checked=len(combined),unique_by_group=counts,intersection=intersections,prior=common)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        result = run(*(Path(v).resolve() for v in sys.argv[1:]),Path(tmp))
    print(json.dumps(result,sort_keys=True,indent=2))
