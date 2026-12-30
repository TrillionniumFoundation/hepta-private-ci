"""Fixed GCS generation. Download only when source gate has passed."""
from view import *
from fetch import META,location
import fetch,decode,integrity
from empty import canonical
SPEC=dict(split="new",shard=16,generation="1717542722987392",size=2398778868,mib=512)


def enable():
    if not any(o["shard"]==16 for o in META["prefixes"]):
        META["prefixes"].append(SPEC.copy())
    check(META["prefixes"][-1]==SPEC,"new file")


def gate():
    raw=json.loads((HERE/"DEVELOPMENT.json").read_bytes())
    main=raw["strict"]["arms"]["primary"]
    check(raw["evaluation"]=="old" and main["utility"]>0 and main["proposals"]>=5 and
          5*main["hit"]>4*main["proposals"],"development gate")


def load(root,split):
    if split=="new":
        enable()
        gate()
        info=json.loads((HERE/"CRC16.json").read_bytes())
    else:
        info=json.loads((BASE/"CRC_HOLD.json").read_bytes())
    for (path,meta),want in zip(prefixes(HERE/".scratch" if split=="new" else root,"new" if split=="new" else "hold"),info,strict=True):
        check(want["sha256"]==meta["sha256"] and want["shard"]==meta["shard"],"prefix")
        yield from records(path,meta)
        check(meta["complete"]==want["complete"],"record count")


if __name__=="__main__":
    from evaluate_start import lock
    enable()
    gate()
    lock()
    root=Path(sys.argv[1])
    print(fetch.fetch(root,16))
    print(json.dumps(integrity.audit(root,"new"),indent=2))
