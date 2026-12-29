"""One full original model per decision. An optional terminal action uses its own bank."""
from pathlib import Path
import gzip
import json
import struct
import sys
import time

from nine_marginal import ARMS,LAWS,SPLITS,MANIFEST,check,pin
from nine_original import checked,start,evaluator

BASES = tuple(sorted(set(ARMS)-{"analytic_terminal"}))
MENU = tuple(name+suffix for name in BASES for suffix in ("","_side"))


def dispatch(callback,name,public,state,mask,word):
    base = name.removesuffix("_side")
    action = callback(base,public,state,mask,word)
    if name==base or action not in (4,5):
        return action
    row = callback.rows[-1]
    check(row["label"]==base and row["action"]==action,"single model")
    bank = struct.unpack("<9d",bytes.fromhex(row["prediction_f64le_hex"]["bank"]))
    check(0<=bank[7]<=1,"terminal probability")
    final = 5 if bank[7]>.5 else 4
    check(mask[final],"legality")
    return final


class Study:
    def __init__(self,root,freeze,menu,n):
        check(n>0 and len(menu)==len(set(menu)) and set(menu)<=set(MENU),"menu")
        self.s = start(root,freeze,tuple(menu))
        self.menu = tuple(menu)
        self.n = n
        self.seen = 0
        self.evaluation = None
        self.started = time.monotonic()

    def attach(self,seal,digest):
        check(self.evaluation is None,"single binding")
        self.evaluation = evaluator(self.s,seal,digest)

    def budget(self,c):
        self.s.d.budget(c)
        check(c["conditional_PMF_attempts"]<=len(self.menu)*2*self.n,"declared size")

    def choose(self,label,*args):
        return dispatch(self.s.callback,label,*args)

    def run(self,public):
        check(self.seen<self.n and self.evaluation is not None,"world budget")
        self.seen += 1
        s = self.s
        w = s.m.policy_flow.ReachableOriginalPolicy(public,s.api,s.actors["e6"],
                                                     self.evaluation,self.choose,s.counts,self.budget)
        result = {law:{name:w.evaluate(law,name) for name in self.menu} for law in LAWS}
        seen = s.callback.take()
        check(len(seen)==len(w.actions),"one callback per visited physical state and policy")
        return result

    def report(self):
        s = self.s
        check(self.n==self.seen and s.counts["complete_conditional_PMFs"]==2*self.n*len(self.menu),
              "full coverage")
        count = s.counts["policy_callback_returns"]
        check(count==sum(s.counts[a+"_full_Actor_predict_returns"] for a in BASES)
              and s.fenv.observe()["controls"]==s.controls,"policy count")
        return dict(worlds=self.seen,pmfs=s.counts["complete_conditional_PMFs"],
                    forwards=count,wall_seconds=time.monotonic()-self.started)


def develop(root,old,output):
    # Reuse the archived base arms after their independent full replay.
    study = Study(root,old/"FROZEN_BINDING.private.json",tuple(k+"_side" for k in BASES),1024)
    s = study.s
    inv = json.loads(checked(old/"OUTPUT_MANIFEST.private.json",
                             dict(bytes=485180,sha256=MANIFEST)))["files"]
    tag = "CANDIDATES_BEFORE_TRUTH_AND_ENTROPY.private.json"
    original = json.loads(checked(old/tag,inv[tag]))
    # The 7 extra policies use only their own learned bank. Selection between
    # policies happens after this development run and can use both laws.
    seal = s.d.wire(dict(stage="candidates_frozen",selection_law="learned",
                         historical=original,development=True,menu=MENU,
                         driver=pin(Path(__file__).read_bytes())))
    study.attach(seal,pin(seal))
    with output.open("xb") as f, gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0) as out:
        for k in range(1024):
            split = SPLITS[k%2]
            term = f"worlds/{split}/{k//2:04}.jsonl.gz"
            prior = json.loads(gzip.decompress(checked(old/term,inv[term])))
            check((prior["split"],prior["index"],prior["pair_id"])==(split,k//2,k//2),"pair")
            now = study.run(prior["public"])
            record = {"split":split,"index":k//2,"laws":{}}
            for law,items in now.items():
                data = {arm:s.domain.distribution_wire(v) for arm,v in items.items()}
                data.update({arm:prior["laws"][law][arm] for arm in BASES})
                for arm in BASES:
                    check(data[arm]["calls"]==data[arm+"_side"]["calls"],"call mean")
                    check(all(data[arm][name]==data[arm+"_side"][name] for name in
                              ("fees","calls","completion")),"stopping")
                check(data["e6_side"]==prior["laws"][law]["analytic_terminal"],"terminal control")
                record["laws"][law] = data
            out.write(s.d.wire(record))
            if (k+1)%256==0:
                print(k+1,flush=True)
    return dict(development=True,new_worlds=0,active=False,menu=MENU,base_pmfs_read=16384,
                artifact=pin(output.read_bytes()),**study.report())


if __name__=="__main__":
    report = develop(*map(Path,sys.argv[1:4]))
    print(json.dumps(report,sort_keys=True))
    with Path(sys.argv[4]).open("x") as f:
        f.write(json.dumps(report,sort_keys=True)+"\n")
