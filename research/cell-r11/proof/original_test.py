"""Optional cross-check with the previous implementation of the V10 judge."""
import sys
from intervention import *
import json


def test(original):
    sys.path.insert(0,str(original))
    from judge import process, RSEED, G, N
    assert (G,N,RSEED)==(10,64,110272)
    data=np.load("v10_inputs.npz")
    workers=np.load("workers.npz")["workers"]
    bank=data["bank"]
    rng=np.random.default_rng(61213)
    masks=np.r_[0,65535,21845,43690,rng.choice(np.arange(1,65535),128,replace=False)]
    for m in masks:
        state=(np.full(N,131),np.full(N,131),[],[])
        for g in range(10):
            option=(int(m)>>(2*g-4))&3 if g>=2 else 3
            mode=["swap_both","swap_judge","swap_top","self"][option]
            state,row=process(bank,mode,g,state,DRAW[g])
            if g>=7:
                np.testing.assert_array_equal(row["worker"],workers[:,m,g-7])
    report=dict(seed=61213,schedules=len(masks),generations=10,paths=64,checked_endpoints=len(masks)*3*64)
    print(report)
    Path("original_test.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    test(Path(sys.argv[1]))
