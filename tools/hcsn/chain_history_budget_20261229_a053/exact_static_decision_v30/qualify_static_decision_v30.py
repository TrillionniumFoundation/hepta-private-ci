"""Finite functional qualification for the proved static decision subclass."""
from pathlib import Path
import hashlib,importlib.util,json,os,resource,signal,sys,time
ROOT=Path(__file__).resolve().parent
COUNT=0
def need(ok,name):
    global COUNT
    COUNT+=1
    if not ok:raise ValueError(name)
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def main():
    started=time.monotonic()
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    resource.setrlimit(resource.RLIMIT_CPU,(20,21))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
    signal.alarm(21)
    planraw=(ROOT/"PLAN_V30.json").read_bytes();plan=json.loads(planraw)
    body=(ROOT/"exact_static_decision.py").read_bytes()
    need(pin(body)==plan["source_pin"],"frozen source")
    spec=importlib.util.spec_from_file_location("a053_exact_static_decision",ROOT/"exact_static_decision.py")
    mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod
    exec(compile(body,str(ROOT/"exact_static_decision.py"),"exec"),mod.__dict__)
    p_states=0
    for p in range(1,65536):
        s=mod.initial(p)
        need(mod.decision(s)==-1,"uniform tie rule")
        for obs in (-1,1):
            t=mod.advance(s,obs)
            lp=p if obs==1 else 65536-p
            need(mod.decision(t)==(1 if lp>65536-lp else -1),"all legal p: exact single likelihood")
            need(mod.decode(mod.encode(t),p)==t,"all-p serialization")
            need(s==mod.State(p,0,0),"immutable input")
            p_states+=1
    grid=0;grid_updates=0
    for p in (1,16384,32768,49152,65535):
        for n in range(66):
            for k in range(n+1):
                s=mod.State(p,n,2*k-n)
                plus=p**k*(65536-p)**(n-k)
                minus=(65536-p)**k*p**(n-k)
                need(mod.decision(s)==(1 if plus>minus else -1),"exact likelihood-product decision")
                need(mod.decode(mod.encode(s),p)==s,"count-grid round trip")
                if n<65:
                    for obs in (-1,1):
                        need(mod.advance(s,obs)==mod.State(p,n+1,2*k-n+obs),"count transition")
                        grid_updates+=1
                grid+=1
    paths=[]
    for name,first in (("positive_then_negative",1),("negative_then_positive",-1)):
        state=mod.initial(49152);rows=[]
        for i,obs in enumerate([first]*32+[-first]*33,1):
            state=mod.advance(state,obs)
            rows.append({"step":i,"observation":obs,"delta":state.delta,"decision":mod.decision(state),"state_hex":mod.encode(state).hex()})
        need(mod.decision(state)==-first,"support-loss path corrected in this static reference")
        paths.append({"name":name,"final_decision":mod.decision(state),"rows":rows})
    maximum=(65536-2)*(2**32-1)
    need(maximum<2**48<2**63,"all legal products fit i64")
    boundaries=[]
    for p in (1,65535):
        for delta in (-(2**32-1),2**32-1):
            state=mod.State(p,2**32-1,delta);raw=mod.encode(state)
            need(mod.decode(raw,p)==state,"extreme cursor serialization")
            need(mod.decision(state)==(1 if (2*p-65536)*delta>0 else -1),"extreme decision")
            try:mod.advance(state,1)
            except ValueError as e:need(str(e)=="cursor exhausted","pre-overflow rejection")
            else:raise ValueError("overflow accepted")
            need(mod.encode(state)==raw,"rejection preserves input")
            boundaries.append({"p":p,"cursor":state.cursor,"delta":delta,"decision":mod.decision(state)})
    bad=[
      ("p_zero",lambda:mod.initial(0)),("p_high",lambda:mod.initial(65536)),
      ("bool_parameter",lambda:mod.initial(True)),
      ("negative_cursor",lambda:mod.validate(mod.State(49152,-1,0))),
      ("large_cursor",lambda:mod.validate(mod.State(49152,2**32,0))),
      ("delta_extent",lambda:mod.validate(mod.State(49152,1,3))),
      ("wrong_parity",lambda:mod.validate(mod.State(49152,2,1))),
      ("observation_zero",lambda:mod.advance(mod.initial(49152),0)),
      ("bool_observation",lambda:mod.advance(mod.initial(49152),True)),
      ("short_state",lambda:mod.decode(b"",49152)),
      ("long_state",lambda:mod.decode(mod.encode(mod.initial(49152))+b"x",49152)),
      ("wrong_version",lambda:mod.decode(b"ZZZZ"+mod.encode(mod.initial(49152))[4:],49152)),
      ("wrong_parameter",lambda:mod.decode(mod.encode(mod.initial(49152)),16384)),
      ("old_q30_header",lambda:mod.decode(b"BQ30"+mod.encode(mod.initial(49152))[4:],49152))]
    rejects=[]
    for name,fn in bad:
        try:fn()
        except ValueError as e:rejects.append({"name":name,"error":str(e)})
        else:raise ValueError("negative accepted: "+name)
    need(len(rejects)==14,"fourteen rejects")
    need(grid==11055 and grid_updates==21450 and p_states==131070,"finite enumeration extent")
    need((ROOT/"exact_static_decision.py").read_bytes()==body and (ROOT/"PLAN_V30.json").read_bytes()==planraw,"source and plan unchanged")
    result={"schema":"a053.exact-static-counter.qualification-v30","passed":True,"predicates":COUNT,"predicates_are_not_experiments":True,"all_legal_p_values":65535,"one_observation_states":p_states,"count_grid_states":grid,"count_grid_updates":grid_updates,"constructed_paths":paths,"extreme_states":boundaries,"rejections":rejects,"maximum_abs_product":maximum,"state_bytes":20,"tie_decision":-1,"domain":{"K":1,"h":0,"prior":"1/2","p_fixed":True},"new_statistical_samples":0,"native_calls":0,"production_binding":False,"Owner_calls":0,"automatic_adoption":False,"general_markov_or_mixture_solution":False,"source_pin":pin(body),"checker_pin":pin(Path(__file__).read_bytes()),"elapsed_seconds":time.monotonic()-started}
    raw=(json.dumps(result,indent=2,allow_nan=False)+"\n").encode()
    with (ROOT/"RESULTS_V30.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    signal.alarm(0)
    print(json.dumps({"passed":True,"predicates":COUNT,"p_values":65535,"grid_states":grid,"grid_updates":grid_updates,"result_pin":pin(raw),"elapsed_seconds":result["elapsed_seconds"]}),flush=True)
if __name__=="__main__":main()
