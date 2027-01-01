"""Frozen new-seed quality protocol; no fitting or production effects."""
from collections import defaultdict
from fractions import Fraction
import hashlib,json,math,os,random
from pathlib import Path
FAMILIES=(("markov_iid",8),("markov_high_hazard",4))
PAIRS,LENGTH,SEED_BASE,SEED_OFFSET=16,64,202701010900000,10000
METHODS=("continuous_uniform_prior","rho_1_128","rho_0","prior_edit","last_observation","oracle")
BANK_METHODS=METHODS[1:4]
METRICS=("observation_nll","observation_brier","latent_nll","latent_brier","latent_accuracy","terminal_accuracy")
ARTIFACTS = (
    ("regime_rho_1_128.npz", "e4ec15b17cbf6d7bcb3faf75b98c696e8ce8c916ed06bd8762e12d278f21c4fd", "ee218ed3b6e446a3fbe01cb81e78d32b629785e012e0adfe596476fa07055630"),
    ("zero_reset_control.npz", "31d4d2fd20fe24928562aeed4f61c537e48df5657b5e09442c5ded56e336c877", "019133f85985f0b9b4095eba0c79855ea2edbe33d83fe8691e33df87a33b3b61"),
)
RUNTIME_ID="f1b54ab0345706c54a24475c4f2d20455d913887754a55edbe886bb1fe174768"
SHAPES={"baseline_log_joint":(3,64,65,12,2),"baseline_forecast":(3,64,64),"baseline_outputs":(3,64,64,2),"continuous_forecast":(64,64),"continuous_outputs":(64,64,2),"continuous_summary":(64,64,7),"oracle_forecast":(64,64),"oracle_posterior":(64,65),"last_forecast":(64,64),"last_posterior":(64,64)}
SUMMARY_COLUMNS=("posterior_plus","posterior_p_mean","posterior_h_mean","covariance_p_sign","covariance_h_sign","covariance_p_h","mass_sum")
def require(ok,message):
    if not ok: raise ValueError(message)
def digest(raw): return hashlib.sha256(raw).hexdigest()
def write_json(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    require(len(raw)<=4*1024*1024,"JSON byte quota")
    with Path(path).open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
def file_digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        while True:
            chunk=f.read(1024*1024)
            if not chunk: break
            h.update(chunk)
    return h.hexdigest()
def inventory(root):
    return {str(p.relative_to(root)):{"bytes":p.stat().st_size,"sha256":file_digest(p)} for p in sorted(Path(root).rglob("*")) if p.is_file()}
def call(counts,name,fn,*args,**kwargs):
    counts["entered"][name]+=1
    value=fn(*args,**kwargs)
    counts["completed"][name]+=1
    return value

def fresh_inputs(counts):
    class CountedRandom(random.Random):
        def getrandbits(self,k):
            counts["entered"]["generator_getrandbits_calls"]+=1
            counts["entered"]["generator_getrandbits_bits_requested"]+=k
            value=super().getrandbits(k)
            counts["completed"]["generator_getrandbits_calls"]+=1
            counts["completed"]["generator_getrandbits_bits_requested"]+=k
            return value
    rows=[]
    for g,(family,denom) in enumerate(FAMILIES):
        for pair in range(PAIRS):
            seed=SEED_BASE+g*SEED_OFFSET+pair
            rng=call(counts,"generator_constructors",CountedRandom,seed)
            latent=1 if call(counts,"generator_randrange_calls",rng.randrange,2) else -1
            obs=[];truth=[]
            for t in range(LENGTH):
                if t and call(counts,"generator_randrange_calls",rng.randrange,denom)==0: latent=-latent
                x=latent if call(counts,"generator_randrange_calls",rng.randrange,5)!=0 else -latent
                obs.append(x);truth.append(latent)
            for mirror in (1,-1):
                rows.append({"family":family,"pair":pair,"seed":seed,"mirror":mirror,"hazard_denominator":denom,"observations":[mirror*x for x in obs],"latent_truth":[mirror*x for x in truth]})
    return rows

def stream_metrics(observations,truths,forecast,plus,minus,latent_logprob=None,exact_oracle=None):
    result={k:0. for k in METRICS};zero={"observation":0,"latent":0}
    for t,(x,y) in enumerate(zip(observations,truths)):
        f,p,m=float(forecast[t]),float(plus[t]),float(minus[t])
        require(all(math.isfinite(z) for z in (f,p,m)),"finite saved output")
        require(0<=f<=1 and p>=-1e-12 and m>=-1e-12 and p<=1+1e-12 and m<=1+1e-12 and abs(p+m-1)<=1e-12,"raw output domain")
        op=f if x==1 else 1-f
        if op==0: zero["observation"]+=1
        else: result["observation_nll"]-=math.log(op)/LENGTH
        result["observation_brier"]+=(f-int(x==1))**2/LENGTH
        chosen=p if y==1 else m
        if latent_logprob is not None: result["latent_nll"]-=float(latent_logprob[t][0 if y==1 else 1])/LENGTH
        elif chosen==0: zero["latent"]+=1
        else:
            require(chosen>0,"latent raw probability positive")
            result["latent_nll"]-=math.log(chosen)/LENGTH
        result["latent_brier"]+=(p-int(y==1))**2/LENGTH
        decision=(exact_oracle[t]>Fraction(1,2)) if exact_oracle is not None else p>m
        result["latent_accuracy"]+=int(decision==(y==1))/LENGTH
    result["terminal_accuracy"]=int(decision==(truths[-1]==1))
    for target in zero:
        if zero[target]:result[target+"_nll"]=None
    return {"values":result,"zero_probability_events":zero,"nll_semantics":"null with a positive zero-probability count means +infinity; no clipping"}

def summarize(records):
    result={}
    for family,_ in FAMILIES:
        pairs=[]
        for pair in range(PAIRS):
            rows=[r for r in records if r["family"]==family and r["pair"]==pair]
            require([r["mirror"] for r in rows]==[1,-1],"complete ordered mirror pair")
            values={m:{k:(None if any(r["metrics"][m]["values"][k] is None for r in rows) else math.fsum(r["metrics"][m]["values"][k] for r in rows)/2) for k in METRICS} for m in METHODS}
            delta={b:{k:(None if values["continuous_uniform_prior"][k] is None or values[b][k] is None else values["continuous_uniform_prior"][k]-values[b][k]) for k in METRICS} for b in METHODS[1:]}
            pairs.append({"pair":pair,"values":values,"continuous_minus_fixed_comparator":delta})
        means={m:{k:(None if any(p["values"][m][k] is None for p in pairs) else math.fsum(p["values"][m][k] for p in pairs)/PAIRS) for k in METRICS} for m in METHODS}
        result[family]={"independent_seed_pairs":PAIRS,"flows":2*PAIRS,"pairs":pairs,"means":means,"primary_mean_continuous_minus_rho_1_128_latent_nll":math.fsum(p["continuous_minus_fixed_comparator"]["rho_1_128"]["latent_nll"] for p in pairs)/PAIRS,"secondary_mean_prior_edit_minus_rho_0":{k:math.fsum(p["values"]["prior_edit"][k]-p["values"]["rho_0"][k] for p in pairs)/PAIRS for k in METRICS}}
    return result
