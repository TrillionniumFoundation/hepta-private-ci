"""Check integer witnesses without a linear-programming solver. Run with Python -B."""
import hashlib
from codebook import *
from direct import compare


def read(name):
    return json.loads(Path(name).read_text())


def test():
    assert __debug__, "run without -O"
    data = dict(np.load("v10_inputs.npz", allow_pickle=False))
    assert hashlib.sha256(Path("v10_inputs.npz").read_bytes()).hexdigest()==read("sources.json")["v10_inputs.npz"]
    W = np.load("workers.npz",allow_pickle=False)["workers"]
    assert W.shape==(64,65536,3) and W.dtype==np.uint8
    T = payoffs(data)
    check_source(data,T)
    for j,g in enumerate((8,9,10)):
        span = 4**(g-2)
        assert np.array_equal(W[:,:,j],np.tile(W[:,:span,j],4**(10-g)))
        for k, option in enumerate((3,0,2,1,0)):
            m = 0 if k==1 else ((span//4)-1)+option*(span//4)
            assert np.array_equal(W[:,m,j],data["trace"][k,g-1,:,-2])
    print("V10 references and time consistency checked",flush=True)
    bank = data["bank"]
    rng=np.random.default_rng(12342026)
    for p in range(64):
        m=int(rng.integers(0,65536))
        rows=serial(bank,p,m)
        assert np.array_equal(rows[7:,-2], W[p,m])
        g=p%10
        changed=bank.copy()
        changed[2*g+1:]=rng.random(changed[2*g+1:].shape)
        test=serial(changed,p,m)
        assert np.array_equal(test[:g],rows[:g])
        assert np.array_equal(test[g,:8],rows[g,:8])
    print("64 single-schedule replays and 64 future-outcome perturbations checked",flush=True)
    scores = aggregate(T,W)
    audit_table=attribution(scores)
    archived=list(csv.DictReader(open("attribution.csv")))
    assert len(audit_table)==len(archived)==96
    for ref,actual in zip(archived,audit_table,strict=True):
        assert ref["panel"]==actual[0] and int(ref["source_generation"])==actual[1] and ref["control"]==actual[2]
        assert np.allclose(np.array(list(ref.values())[3:],float),actual[3:],rtol=0,atol=1.e-14)
    assert compare(data,W,T)==read("direct.json")
    print("96 marginal contributions and all same-history controls checked",flush=True)
    count=0
    for case,(label,setting,valid,diff,xs) in zip(read("bounds.json"),scenarios(T,W,scores),strict=True):
        assert (case["active"],case["scope"])==(label,setting)
        lo,hi = audit(xs,case["weights"],case["mixture"])
        assert lo==case["lower"] and hi==case["upper"] and 0 <= hi-lo < 1e-7
        if setting=="common":
            best=diff.min(1).argmax()
            assert case["best_mask"]==int(valid[best])
            assert case["best_common_pure"]==(diff[best]/(64*SCALE)).tolist()
            assert case["actual"]==(diff[-1]/(64*SCALE)).tolist()
            assert case["single_coordinate_ceiling"]==(diff.max(0)/(64*SCALE)).tolist()
        count+=1
    assert count==12
    print("12 lower and upper bounds checked",flush=True)
    widths={}
    for case in read("channels.json"):
        A=project(case["dual"],W,T,case["kind"])
        verified=check(A,case["r"])
        assert all(case[k]==v for k,v in verified.items())
        widths[case["kind"]]=verified["required"]
    assert len(widths)==3
    for case in read("information.json"):
        A=project(case["dual"],W,T,case["kind"])
        verified=verify(A,case["h"],case["t"])
        assert all(case[k]==v for k,v in verified.items() if k!="bits_approx")
    observed={}
    for case in [*read("codebooks.json"),read("seven.json")]:
        verified=verify_dictionary(T,W,case["kind"],case["mass"])
        assert all(case[k]==v for k,v in verified.items())
        assert widths[case["kind"]]<=verified["symbols"]
        observed[case["kind"]]=min(observed.get(case["kind"],64),verified["symbols"])
    assert widths==observed
    print("Exact minimal message alphabets",widths,flush=True)
    print("Verified all arithmetic without importing an optimizer.")


if __name__=="__main__":
    test()
