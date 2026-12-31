"""R1: retained, bounded exact arithmetic revalidation; no native or model run."""
from pathlib import Path
from fractions import Fraction
import ast, hashlib, json, os, resource, signal, struct, time
ROOT = Path(__file__).resolve().parent
Q, M = 1 << 16, 1 << 30
COUNT = 0
def need(ok, label):
    global COUNT
    COUNT += 1
    if not ok: raise ValueError(label)
def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def save(name, value):
    raw=(json.dumps(value,indent=2,allow_nan=False)+"\n").encode()
    with (ROOT/name).open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    return pin(raw)
def direct(a,b,p,observed):
    pa,pb=(p,Q-p) if observed else (Q-p,p)
    u,v=a*pa//Q,b*pb//Q
    total=u+v
    need(total>0,"positive normalization mass")
    return u*M//total,v*M//total
def main():
    started=time.monotonic()
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(20,21))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024**2,8*1024**2))
    signal.alarm(21)
    source=ROOT/"source-0-native_bayes_q30.py"
    body=source.read_bytes()
    need(pin(body)=={"bytes":3793,"sha256":"49ac21a9c6deb3a9f464b3753cb9670c260c65010ab4070540bd98b960c99c31"},"fixed upstream reference")
    names={"encode_config","encode_state","decode_state","integer_reference"}
    parsed=ast.parse(body)
    selected=[n for n in parsed.body if isinstance(n,ast.FunctionDef) and n.name in names]
    need({n.name for n in selected}==names,"exact four original functions")
    env={"struct":struct,"Q16":Q,"Q30":M}
    exec(compile(ast.Module(body=selected,type_ignores=[]),str(source),"exec"),env)
    encode=env["encode_state"];decode=env["decode_state"];step=env["integer_reference"];config=env["encode_config"]
    old_receipt=json.loads((ROOT/"ORIGINAL_V29_TERMINAL_RECEIPT.json").read_bytes())
    old=json.loads(old_receipt["output"])
    need(old_receipt["exit_code"]==0 and old["success"] is True,"retained original terminal success")
    summaries=[];allrows=[]
    for name,first in [("positive_then_negative",1),("negative_then_positive",0)]:
        observations=[first]*32+[1-first]*33
        cfg=config([49152],[0]);state=encode([M//2],[M//2]);q=Fraction(1,2);first_zero=None
        rows=[]
        for i,y in enumerate(observations,1):
            before=decode(state);p=Fraction(3,4);likep=p if y else 1-p;likem=1-likep
            q=q*likep/(q*likep+(1-q)*likem)
            status,new=step(cfg,state,y)
            actual=decode(new)
            need(status==0,"original reference success")
            need(actual["cursor"]==i and actual["k"]==1,"original cursor and K")
            a,b=actual["a"][0],actual["b"][0]
            need((a,b)==direct(before["a"][0],before["b"][0],49152,y),"independent recurrence agrees")
            need(0<q<1,"true posterior preserves both supports")
            need(0<a+b<=M and min(a,b)>=0,"legal integer mass")
            if min(a,b)==0 and first_zero is None:first_zero=i
            if first_zero is not None:
                need((a,b)==((M,0) if first else (0,M)),"observed absorbing state")
            rows.append({"step":i,"observation":y,"integer_state":[a,b],"exact_plus":str(q),"integer_plus":str(Fraction(a,a+b)),"state_hex":new.hex()})
            state=new
        a,b=decode(state)["a"][0],decode(state)["b"][0]
        prediction=1 if a>b else -1
        exact_prediction=1 if q>Fraction(1,2) else -1
        risk=1-q if prediction==1 else q
        bayes=min(q,1-q)
        summary={"path":name,"steps":65,"first_zero_step":first_zero,"erased_component":"minus" if first else "plus","final_integer_state":[a,b],"final_exact_plus":str(q),"final_integer_plus":str(Fraction(a,a+b)),"integer_prediction":prediction,"exact_bayes_prediction":exact_prediction,"conditional_integer_error_probability":str(risk),"conditional_bayes_error_probability":str(bayes),"conditional_excess_error_probability":str(risk-bayes)}
        need(summary==old["summaries"][len(summaries)],"complete original terminal summary agrees")
        need(first_zero==19 and risk-bayes==Fraction(1,2),"fixed counterexample")
        summaries.append(summary);allrows.append({"name":name,"rows":rows})
    controls=[]
    for p in [1,2,32768,49152,65534,65535]:
        for y in [0,1]:
            for a,b in [(M,0),(0,M)]:
                status,out=step(config([p],[0]),encode([a],[b],65),y)
                actual=decode(out)
                need(status==0,"boundary control accepted")
                need(actual=={"k":1,"cursor":66,"a":[a],"b":[b]},"absorbing boundary control")
                need(direct(a,b,p,y)==(a,b),"independent boundary recurrence")
                controls.append({"p_q16":p,"observed":y,"before":[a,b],"after":[actual["a"][0],actual["b"][0]],"status":status})
    need(len(controls)==24 and sum(len(x["rows"]) for x in allrows)==130,"fixed finite extent")
    need(source.read_bytes()==body,"original source unchanged")
    result={"schema":"a053.q30-support-loss.exact-r1","success":True,"summaries":summaries,"trajectories":allrows,"boundary_controls":controls,"checks":COUNT,"updates":130,"controls":24,"new_statistical_samples":0,"native_calls":0,"model_calls":0,"training_calls":0,"random_calls":0,"original_raw_result_recovered":False,"original_terminal_summaries_match":True,"original_raw_pin_only":old["result_pin"],"this_is_a_new_revalidation_execution":True,"source_pin":pin(body),"checker_pin":pin(Path(__file__).read_bytes()),"limitations":["Two constructed positive-probability observation paths; no population-frequency claim","Original native wrapper function is used only as integer reference after selecting four functions; no native program or compiler invoked","No claim that the new result recreates the lost original 73198 bytes"],"elapsed_seconds":time.monotonic()-started}
    outpin=save("RESULTS_R1.json",result)
    signal.alarm(0)
    print(json.dumps({"success":True,"checks":COUNT,"summaries":summaries,"result_pin":outpin,"elapsed_seconds":result["elapsed_seconds"]}),flush=True)
if __name__=="__main__":
    main()
