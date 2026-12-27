"""All maximal four-level triples from the same 20 immutable words."""
from memory import (ROOT_B,BASE,CTX,F,np,math,worlds,pressure,TEST,HERE,context,sys,
                    json,sha256,codec,OWN,Counter,time,itertools)
from compact import Compact,compile_payload
from refinement import Nested,shell,plan,score
from assessment import hash_file
from experiment import E6

PIN="722d8ea97497ce222ed2458573bd9c15cd9970fa14e0de1d1505d2c78a35bc28"
SEED=5741120051


class Complete(Compact):
    def __init__(self):
        core=Nested(4)
        self.words=core.words
        index={(j,k):cols[j] for t,cols in zip(core.keys,core.reuse)
               for j,k in enumerate(t) if k}
        assert len(index)==20
        self.keys=shell(4)
        assert set(core.keys)<=set(self.keys)
        refs=[[index[j,k] if k else j for j,k in enumerate(t)] for t in self.keys]
        raw=np.asarray(refs,dtype="u1").tobytes()
        self.payload=b"PB03"+core.payload[4:196]+raw
        self.reuse=np.frombuffer(self.payload[196:],dtype="u1").reshape(-1,4)
        assert self.payload[36:196]==compile_payload()[36:196]
        self.audit=dict(words=len(index),heads=len(refs),bytes=len(self.payload),
                        additional_bytes=len(self.payload)-len(core.payload),
                        sha=sha256(self.payload).hexdigest())
        for row in self.words[self.reuse]:
            assert np.count_nonzero(row!=ROOT_B)<=3
            assert sum((F(y)-F(x))**2 for x,y in zip(ROOT_B,row))<=F(25,64)
        assert all(np.array_equal(self.words[self.reuse[self.keys.index(t)]],core.words[idx])
                   for t,idx in zip(core.keys,core.reuse))
        # Every integer triple passing the squared norm is dominated by a selected corner.
        for t in itertools.product(range(5),repeat=3):
            if sum(5 if k==4 else k for k in t)<=5:
                assert any(m>=t[0] and n>=t[1] and z>=t[2] and rest==0
                           for m,n,rest,z in self.keys)


def assess(rows,law):
    # The last slot from the preceding four-way evaluator holds the new head bank.
    out=score(rows,law)
    out["complete"]=out.pop("nine")
    return out


def run():
    pins={f:hash_file(HERE/f) for f in ("CLOSURE.md","memory.py","compact.py","refinement.py","closure.py")}
    assert pins["CLOSURE.md"]==PIN
    first=Nested(4)
    final=Complete()
    prior=worlds.sample(TEST,686,"policy_memory_eval")[685]
    check=plan(pressure(prior,"stress"),first,final)
    samples=worlds.sample(SEED,2048,"pm_closure")
    groups={k:[plan(pressure(p,k),first,final) for p in samples] for k in ("iid","stress","mixed")}
    identity={name:sha256(codec.canonical([r["seal"] for r in group])).hexdigest()
              for name,group in groups.items()}
    seal=sha256(codec.canonical([pins,first.audit,final.audit,identity])).hexdigest()
    print("Closed standard shell",seal,file=sys.stderr,flush=True)
    independent=context.load_independent(codec.decode(E6)["nominal_raw"],31)
    panels={}
    for k,rows in groups.items():
        counts=Counter()
        for r in rows:
            counts.update(r["counts"])
        examples=sum([r["witnesses"] for r in rows],[])
        panels[k]=dict(worlds=len(rows),leaves=sum(len(r["rows"]) for r in rows),
                    example_count=len(examples),examples=examples[:6],counts=counts,
                    learned=assess(rows,OWN),independent=assess(rows,independent))
    return dict(source_pins=pins,small=first.audit,complete=final.audit,seal=seal,
                regression=check["witnesses"],panels=panels)


if __name__=="__main__":
    print(json.dumps(run(),indent=1,allow_nan=False))
