"""Verify the actual HIA output and reject the candidate within a private scratch slot."""
import argparse,sys,json,struct,tempfile,hashlib,os
from pathlib import Path
from collect import EXPECTED
from execute import plan

HERE=Path(__file__).resolve().parent
HIA="46effc7019876d60618bafe3ddca9f5156dc951d01ba6d17e0f9ddd9e230189f"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def le(raw,codec):
    return [struct.pack("<d",x).hex() for x in codec.decode(raw)["network"]["b2"][:3]]


def replace_checked(slot, expected, body):
    # The caller owns a fresh single-writer directory. This check is not a
    # multi-writer compare-and-swap and does not guarantee crash recovery.
    if sha(slot)!=expected:
        raise RuntimeError("stale slot")
    pending=slot.with_suffix(".pending")
    with pending.open("xb") as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(pending,slot)
    if slot.read_bytes()!=body:
        raise RuntimeError("readback")


def main():
    if not __debug__:
        raise RuntimeError("assertions required")
    parser=argparse.ArgumentParser()
    for n in ("native","evidence","study","input"):
        parser.add_argument("--"+n,type=Path,required=True)
    parser.add_argument("--receipt",type=Path,default=HERE/"native.json")
    args=parser.parse_args()
    sys.path.insert(0,str(args.study.resolve()))
    import study as s
    s.load(args.native,args.evidence)
    codec=s.g.codec
    recorded=json.loads(args.receipt.read_bytes())
    assert sha(HERE/"execute.py")==recorded["driver_sha256"]
    assert sha(HERE/"bias.hia")==HIA==recorded["hia_sha256"]
    assert sha(args.input)==recorded["input_sha256"]
    assert sha(args.study/"separate.json")==EXPECTED
    d=json.loads(args.input.read_bytes())
    result=json.loads((args.study/"separate.json").read_bytes())
    assert plan(d["rows"],s.ray,s.ray.intersect)==recorded["proposal"]
    assert recorded["proposal"]["selected"]==result["selected"]
    assert recorded["gate"]==d["gate"]
    assert recorded["mask"]==s.ray.reject(*d["gate"])==19
    original=s.g.E6
    assert le(original,codec)==recorded["original_le"]==recorded["restored_le"]
    proposed=[struct.unpack("<d",bytes.fromhex(x))[0] for x in recorded["candidate_le"]]
    old=s.g.BASE.network["b2"][:3]
    delta=s.np.zeros((3,49))
    delta[:,48]=s.np.array(proposed)-old
    edited,receipt=codec.apply(original,delta,s.F(5,8))
    assert le(edited,codec)==recorded["candidate_le"]
    assert receipt==result["receipt"] and receipt["edited"]["sha256"]==d["candidate"]
    with tempfile.TemporaryDirectory(prefix="private-bias-replay-") as directory:
        slot=Path(directory)/"active"
        slot.write_bytes(original)
        replace_checked(slot,receipt["base"]["sha256"],edited)
        try:
            replace_checked(slot,receipt["base"]["sha256"],original)
        except RuntimeError as exc:
            if str(exc)!="stale slot":
                raise
        else:
            raise AssertionError("stale input was accepted")
        assert slot.read_bytes()==edited
        if recorded["mask"]:
            inverse=[struct.unpack("<d",bytes.fromhex(x))[0] for x in recorded["restored_le"]]
            assert inverse==codec.decode(original)["network"]["b2"][:3]
            restored=codec.restore(slot.read_bytes(),original,receipt)
            replace_checked(slot,receipt["edited"]["sha256"],restored)
        assert slot.read_bytes()==original
        print(json.dumps(dict(parent=receipt["base"],edited=receipt["edited"],final=codec.pin(slot.read_bytes()),
               exact_complete_restoration=True,stale_update_rejected=True,reject_mask=recorded["mask"],
               changed_words=receipt["changed_saved_coordinates"],
               source_sha256=sha(Path(__file__)),receipt_sha256=sha(args.receipt),
               new_forward_passes=0,production_adopted=False),indent=2,sort_keys=True))


if __name__=="__main__":
    main()
