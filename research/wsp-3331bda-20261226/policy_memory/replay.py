"""Rebuild the frozen experiment and compare every eligible compact route."""
from memory import (Bank,Counter,np,json,HERE,time,sha256,codec,CTX,BASE,
                    MARGIN,possible,action,MODEL)
from compact import Compact,compile_payload
from run import run
from unittest.mock import patch


def without_timing(obj):
    if isinstance(obj,list):
        return [without_timing(x) for x in obj]
    if isinstance(obj,dict):
        return {k:without_timing(v) for k,v in obj.items()
                if k not in {"cpu_ns","cpu_secs","compile_seconds","solve_seconds"}}
    return obj


def verify():
    payload=compile_payload()
    compact=Compact(payload)
    events=Counter()
    rejected=[]
    winner=Bank.choose
    def audit(bank,p,state,pred,q,only=None):
        ref=winner(bank,p,state,pred,q,only)
        if bank.name!="analytic" or only is not None:
            return ref
        start=time.process_time_ns()
        result=compact.pick(p,state,pred,q)
        events["compact_cpu_ns"]+=time.process_time_ns()-start
        assert result==ref
        events["queries"]+=1
        events["accepted"]+=int(bool(result))
        if not result:
            out=compact.forward(p,state,pred)
            mask=CTX.legal(p,state)[1:4]
            peak=np.maximum(0.,np.max(np.where(mask,out[:,:3],-np.inf),axis=1))
            gaps={str(y):float(max((2*y-1)*np.tanh(out[:,3]/2)-peak)) for y in possible(q)}
            rejected.append(dict(world=p["id"],failure=p["failure_probability"],tick=state["tick"],
                     history=[h["observation"] for h in state["history"]],q=str(q),
                     baseline=pred["q"],legal=CTX.legal(p,state),best_margins=gaps))
            return ref
        for y,i in zip(possible(q),result):
            expected=bank.actors[i].network["b2"]
            assert np.array_equal(expected.view("u8"),compact.words[compact.reuse[i]].view("u8"))
            events["heads_checked"]+=1
        return ref
    with patch.object(Bank,"choose",audit):
        rerun=run()
    stored=json.loads((HERE/"results.json").read_text())
    assert without_timing(json.loads(json.dumps(rerun)))==without_timing(stored)
    assert compact.payload==compile_payload()
    return dict(payload_sha=sha256(payload).hexdigest(),bytes=len(payload),checks=events,
                planning_digest=rerun["plans"],missed_nodes=rejected,
                compact_sha=sha256((HERE/"compact.py").read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(verify(),indent=1,allow_nan=False))
