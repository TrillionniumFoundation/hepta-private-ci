"""Rebuild compact records independently. Test interrupted states using a scratch copy, never touching the service."""
import json
from pathlib import Path
import shutil
import sys
import tempfile

import follow_host as live
from intent_host import SCORE, ROW, persist
from sense_prepare import HERE, check, digest, dump, pin


def run(stack, old, masks, reference, src):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for p in old.glob("mixed_*.z"):
            shutil.copyfile(p,root/p.name)
        shutil.copyfile(masks,root/"follow_d.z")
        check(digest(src)==live.HOST,"D test")
        bc = root/"before"
        bc.mkdir()
        for name in ("selected","used","validation"):
            shutil.copyfile(reference/name,bc/name)
        out = root/"after"
        out.mkdir()
        prior = live.restore(stack,root,bc)
        items,table = live.planned(root,prior["validation"])
        manifest = dump(dict(c=prior["test_ledger"],selection=prior["witness"],cases=table["cases"],
                             cut=live.CUT,host=live.HOST))
        def compose(records):
            pairs = []
            for row in records:
                *_,chosen,truth = ROW.unpack(row)
                pairs.append(row+SCORE.pack((1<<32) if chosen==truth else 0))
            return b"".join(pairs)
        first = compose(items[:live.CUT])
        last = compose(items[live.CUT:])
        next_at = dump(dict(parent=pin(manifest),receipt=pin(first),from_row=live.CUT))
        failures = {}
        def replay():
            return live.run("check",stack,root,bc,out)
        def refuse(name):
            try:
                replay()
            except (ValueError,FileNotFoundError) as e:
                failures[name] = "absent" if isinstance(e,FileNotFoundError) else str(e)
            else:
                raise ValueError("unexpected success")
        def no_retry(name,phase):
            # Existing marker must refuse a second dispatch before the dummy executable can run.
            try:
                live.run(phase,stack,root,bc,out,src,src)
            except FileExistsError:
                failures[name] = "already claimed"
            else:
                raise ValueError("repeat was not refused")
        for key,data in (("intent",manifest),("first",first),("continue",next_at),("second",last)):
            refuse("missing_"+key)
            persist(out,key,data)
            if key=="intent":
                no_retry("uncertain_first","first")
            if key=="continue":
                no_retry("uncertain_second","second")
        expected = json.loads((HERE/"follow_live.json").read_bytes())["result"]
        check(replay()==expected,"reference")
        for k in ("intent","first","continue","second"):
            path = out/k
            raw = path.read_bytes()
            changes = {"truncated":raw[:-1],"extended":raw+b"x","empty":b""}
            if k in ("first","second"):
                n = ROW.size+SCORE.size
                changes.update(swap=raw[n:2*n]+raw[:n]+raw[2*n:],duplicate=raw[:n]*2+raw[2*n:])
                for pos in (1,2,4,6,10,14,18,22,len(raw)-1):
                    changes["changed_"+str(pos)] = raw[:pos]+bytes([raw[pos]^1])+raw[pos+1:]
            for name,changed in changes.items():
                path.write_bytes(changed)
                refuse(k+"_"+name)
                check(path.read_bytes()==changed,"unexpected repair")
            path.write_bytes(raw)
        no_retry("completed_first","first")
        no_retry("completed_second","second")
        check(replay()==expected,"reopen")
    return dict(code=digest(Path(__file__)),refusals=failures,n=len(failures),live=False,
                reference=digest(HERE/"follow_live.json"),reopened=True)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
