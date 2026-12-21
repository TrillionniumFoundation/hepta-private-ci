"""Fixed HCSNQ001 body, original Pendigits split, seven matched head arms.
Scientific stages are explicit; no test file is opened before FREEZE.json.
"""
import argparse, hashlib, importlib.util, io, json, os, platform, struct, sys, time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
MODELS=("trained_raw","trained_anchored_folded")
MASKS={"full":list(range(9)),"no_bias":list(range(8)),"bias_only":[8]}
LAMBDAS=(1e-8,1e-6,1e-4,1e-2,1.0)
STEPS,LR,BETA1,BETA2,EPS=512,.02,.9,.999,1e-8
PINS={"train.npz":"f2fa113df27bcb7b79f8131e0477b7560b5d44c6788aeccd9bbe92bcb9e47160",
"split.npz":"ebfc06efe1a440a93699e851fe9a31801e87290337905a02ad7781ef06732e20",
"numpy_oracle.py":"57dbe6a76220da09e29e55ca53a071c67cd9d25bff9e0ea447449e6475ede199",
"model_format.py":"85ffa65a857a44df54cbc4b7705d47ece6b3d441fe8cd06e01ca53e4ad806d48",
"trained_raw.hcsnq":"143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299",
"trained_anchored_folded.hcsnq":"0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26",
"original_raw_selected.npz":"c896435c592be5eab59f12d0045c684af2dae93dc6b34a7f454ae5dc67bbfaa2",
"original_anchored_selected.npz":"664fb57393192de45959107c0549165ee41df953a629878f37801a0ab4be528a"}
TEST_SHA="8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015"
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def blob_sha(b):return hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()
def write(p,d):
    p=Path(p)
    if p.exists():raise ValueError("Immutable result already exists: "+str(p))
    p.write_text(json.dumps(d,indent=2,sort_keys=True,allow_nan=False)+"\n")
def read(p):return json.loads(Path(p).read_text())
def module(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s)
    sys.modules[name]=m;s.loader.exec_module(m);return m
def check_pins():
    for n,h in PINS.items():
        if sha(ROOT/n)!=h:raise ValueError("Source/input identity mismatch: "+n)
    for name,h in (("trained_raw.torch_logits.bin","cd3d411b11112d8461f980b308cb19887fd82aa1"),("trained_anchored_folded.torch_logits.bin","25ea478c28e4e03f4eb9953617d29c1398c431d6")):
        if blob_sha((ROOT/name).read_bytes())!=h:raise ValueError("Torch fixture identity mismatch")
def data():
    with np.load(ROOT/"train.npz",allow_pickle=False) as z:
        if z.files!=["train"]:raise ValueError("Only official training rows permitted")
        rows=z["train"].copy()
    with np.load(ROOT/"split.npz",allow_pickle=False) as z:
        fit,dev=z["fit"].copy(),z["validation"].copy()
    assert rows.shape==(7494,17) and fit.shape==(5999,) and dev.shape==(1495,)
    assert np.array_equal(np.sort(np.r_[fit,dev]),np.arange(7494))
    rng=np.random.default_rng(20261208851);a=[];b=[]
    for c in range(10):
        i=rng.permutation(np.flatnonzero(rows[:,-1]==c));n=len(i)//5
        b.extend(i[:n]);a.extend(i[n:])
    assert np.array_equal(fit,np.sort(a)) and np.array_equal(dev,np.sort(b))
    return rows,fit,dev
def normalize(rows):
    xy=rows[:,:16].astype(np.float32).reshape(-1,8,2)/50.-1.
    change=np.concatenate((np.zeros_like(xy[:,:1]),np.diff(xy,axis=1)),axis=1)
    pos=np.broadcast_to(np.linspace(-1,1,8,dtype=np.float32)[None,:,None],(*xy.shape[:2],1))
    return np.concatenate((xy,change,pos),axis=-1)
def protocol_check():
    p=read(ROOT/"PROTOCOL.json")
    assert p["runner_sha256"]==sha(__file__)
    assert read(ROOT/"PREPARATION.json")["protocol_sha256"]==sha(ROOT/"PROTOCOL.json")
    check_pins();return p
def prepare():
    check_pins();rows,fit,dev=data()
    normal=normalize(rows[dev])
    exported=b"HCSNI01\0"+struct.pack(">3I",1495,8,10)+normal.astype("<f4").tobytes()+rows[dev,-1].astype(np.uint8).tobytes()
    assert blob_sha(exported)=="27baaaf87cda2505631d42faf71584f9e1807346"
    fmt=module("hcsn_study_format",ROOT/"model_format.py")
    for name in MODELS:
        b=(ROOT/(name+".hcsnq")).read_bytes();assert fmt.encode(fmt.decode(b))==b
    protocol={"schema":"hcsn.fixed-body.seven-arm.ridge-adam.v1","source_commit":"c3a090dc05ece8a6c821cd9fc39fd489ec33d38b",
    "models":MODELS,"pins":PINS,"runner_sha256":sha(__file__),"fit_rows":5999,"development_rows":1495,"official_test_rows":3498,
    "split_seed":20261208851,"official_test_opened":False,"test_history":"UNKNOWN_PRIOR_EXPOSURE_NOT_EXCLUDED",
    "development_independent":False,"development_reason":"Original checkpoint selection and repeated historical diagnostics",
    "normalizer":"f32 xy/50-1, diff with first delta=0, position linspace(-1,1,8), each spatial point repeated 10 numerical ticks; cast f64 after normalization",
    "fixed_body":"First 76 f64 words, file bytes [198:806]; exact byte equality for every candidate",
    "masks":MASKS,"arms_per_body":["zero_edit","ridge_full","adam_full","ridge_no_bias","adam_no_bias","ridge_bias_only","adam_bias_only"],
    "no_bias":"Original 10 offsets remain fixed; they are not set to zero",
    "objective":"sum((X@(theta0+delta)-onehot(y))^2)/(2*n)+lambda*sum(delta^2)/2",
    "regularization":"Same delta-centered ridge penalty on every editable coordinate, including editable offsets",
    "parameterization":"Original deployed f64 features/head; no method-specific centering, scaling, or whitening",
    "lambdas":LAMBDAS,"adam_steps":STEPS,"adam_learning_rate":LR,"adam_betas":[BETA1,BETA2],"adam_epsilon":EPS,
    "adam_gradient":"Explicit analytic full-batch quadratic gradient; no autograd and no body backward",
    "lambda_selection":"Per checkpoint and mask, lowest direct-ridge dev logit MSE; declaration-order exact tie; same lambda for matched Adam",
    "budget":"Same cached body features, labeled rows, 5 lambdas and writable coordinates; direct 1 linear solve vs Adam exactly 512 updates; shared feature cost and distinct optimization time reported",
    "interpretation":"Finite-step solver comparison, not equal-wall-time or converged-Adam superiority; inspect gradient residual and objective gap before attributing quality differences",
    "scientific_scope":"Supervised no-backprop head fitting; not no-training WSP, body-circuit repair, a trading model, or NDU validation",
    "parity_gates":{"trained_raw":{"max":3e-5,"rms":4e-6,"correct":1135},"trained_anchored_folded":{"max":2e-4,"rms":3e-5,"correct":1357}},
    "test_policy":"All 14 arms frozen before one test attempt. Test does not select lambda, body, mask, step count, or candidate. Retain failures; no silent retry.",
    "uncertainty":"Paired disagreement counts only; absent writer IDs prohibit treating per-row observations as independent writers",
    "cpu":"rog fallback after all 3 Colab AUTH_KEYRING_LOCKED and all 3 Kaggle HTTP_ERROR; one CPU thread, nice10, <=1GiB",
    "runtime":{"python":platform.python_version(),"numpy":np.__version__,"platform":platform.platform()}}
    write(ROOT/"PROTOCOL.json",protocol)
    write(ROOT/"PREPARATION.json",{"protocol_sha256":sha(ROOT/"PROTOCOL.json"),"normalization_byte_parity":True,"split_identity":True,"checkpoint_roundtrip":True,"oracle_forwards":0,"scientific_fits":0,"official_test_opened":False})
    print(json.dumps({"prepared":True,"protocol_sha256":sha(ROOT/"PROTOCOL.json")}),flush=True)
def features(oracle,params,rows,phase,batch=32):
    unique=normalize(rows);out=[];start=time.perf_counter();mass=0.;minimum=1.
    for k in range(0,len(rows),batch):
        result=oracle.forward(params,np.repeat(unique[k:k+batch],10,axis=1).astype(np.float64))
        mass=max(mass,float(result["maximum_mass_error"]));minimum=min(minimum,float(result["minimum_probability"]))
        assert mass<1e-10 and minimum>=-1e-13
        out.append(result["features"])
        if k==0 or (k//batch)%16==0:print(json.dumps({"phase":phase,"rows":min(k+batch,len(rows)),"total":len(rows)}),flush=True)
    return np.concatenate(out),{"seconds":time.perf_counter()-start,"examples":len(rows),"maximum_mass_error":mass,"minimum_probability":minimum}
def qualify():
    p=protocol_check()
    write(ROOT/"QUALIFY_ATTEMPT.json",{"protocol_sha256":sha(ROOT/"PROTOCOL.json"),"time_unix":time.time()})
    rows,fit,dev=data();oracle=module("hcsn_study_oracle",ROOT/"numpy_oracle.py");fmt=module("hcsn_study_format",ROOT/"model_format.py")
    results={}
    # A synthetic derivative check verifies the analytic optimizer formula; no model fitting.
    rng=np.random.default_rng(1007);x=rng.normal(size=(11,3));r=rng.normal(size=(11,2));d=rng.normal(size=(3,2));v=rng.normal(size=(3,2));lam=.17
    h=x.T@x/len(x)+lam*np.eye(3);rhs=x.T@r/len(x);g=h@d-rhs
    fun=lambda z:np.sum((x@z-r)**2)/(2*len(x))+lam*np.sum(z*z)/2
    fd=(fun(d+1e-5*v)-fun(d-1e-5*v))/(2e-5);analytic=float(np.sum(g*v))
    assert abs(fd-analytic)<1e-7
    for name in MODELS:
        params=fmt.decode((ROOT/(name+".hcsnq")).read_bytes())
        phi,timing=features(oracle,params,rows[dev],name+" parity")
        actual=phi@params["readout"]+params["offset"]
        b=(ROOT/(name+".torch_logits.bin")).read_bytes()
        assert b[:8]==b"HCSNP01\0" and struct.unpack(">2I",b[8:16])==(1495,10)
        retained=np.frombuffer(b[16:],dtype="<f4").reshape(1495,10).astype(np.float64)
        difference=actual-retained;maximum=float(np.max(np.abs(difference)));rms=float(np.sqrt(np.mean(difference**2)))
        disagreements=int(np.sum(actual.argmax(1)!=retained.argmax(1)))
        correct=int(np.sum(actual.argmax(1)==rows[dev,-1]))
        limits=p["parity_gates"][name]
        assert maximum<=limits["max"] and rms<=limits["rms"] and disagreements==0 and correct==limits["correct"]
        np.save(ROOT/(name+".dev_features.npy"),phi)
        results[name]={"max_logit_error":maximum,"rms_logit_error":rms,"argmax_disagreements":disagreements,"correct":correct,"timing":timing,"features_sha256":sha(ROOT/(name+".dev_features.npy"))}
    write(ROOT/"PARITY.json",{"status":"PASS","protocol_sha256":sha(ROOT/"PROTOCOL.json"),"models":results,"synthetic_gradient_directional_error":abs(fd-analytic),"scientific_fits":0,"official_test_opened":False})
    print(json.dumps({"parity":"PASS","models":results}),flush=True)
def metric(logits,y):
    q=logits-logits.max(1,keepdims=True);prob=np.exp(q);den=prob.sum(1);prob/=den[:,None];target=np.eye(10)[y]
    return {"correct":int(np.sum(logits.argmax(1)==y)),"rows":len(y),"accuracy":float(np.mean(logits.argmax(1)==y)),
    "logit_mse":float(np.mean((logits-target)**2)),"cross_entropy":float(np.mean(np.log(den)-q[np.arange(len(y)),y])),
    "probability_brier_per_row":float(np.mean(np.sum((prob-target)**2,axis=1)))}
def pair(x,residual,lam):
    started=time.perf_counter();n=len(x);h=x.T@x/n+lam*np.eye(x.shape[1]);rhs=x.T@residual/n
    common_seconds=time.perf_counter()-started
    started=time.perf_counter();direct=np.linalg.solve(h,rhs);direct_seconds=time.perf_counter()-started
    d=np.zeros_like(rhs);m=np.zeros_like(rhs);v=np.zeros_like(rhs);started=time.perf_counter()
    for t in range(1,STEPS+1):
        g=h@d-rhs;m=BETA1*m+(1-BETA1)*g;v=BETA2*v+(1-BETA2)*g*g
        d-=LR*(m/(1-BETA1**t))/(np.sqrt(v/(1-BETA2**t))+EPS)
    adam_seconds=time.perf_counter()-started
    def diag(z,seconds):
        return {"objective":float(np.sum((x@z-residual)**2)/(2*n)+lam*np.sum(z*z)/2),
        "gradient_l2":float(np.linalg.norm(h@z-rhs)),"delta_l2":float(np.linalg.norm(z)),
        "normal_equation_residual_relative":float(np.linalg.norm(h@z-rhs)/max(1.,np.linalg.norm(rhs))),"solver_seconds":seconds}
    assert np.isfinite(direct).all() and np.isfinite(d).all()
    return {"ridge":(direct,diag(direct,direct_seconds)),"adam":(d,diag(d,adam_seconds)),
    "common":{"gram_seconds":common_seconds,"hessian_condition":float(np.linalg.cond(h))}}
def fit_dev():
    protocol_check();parity=read(ROOT/"PARITY.json");assert parity["status"]=="PASS"
    assert parity["protocol_sha256"]==sha(ROOT/"PROTOCOL.json")
    write(ROOT/"FIT_ATTEMPT.json",{"time_unix":time.time(),"parity_sha256":sha(ROOT/"PARITY.json"),"test_opened":False})
    rows,fit,dev=data();oracle=module("hcsn_study_oracle",ROOT/"numpy_oracle.py");fmt=module("hcsn_study_format",ROOT/"model_format.py")
    report={};frozen=[]
    for name in MODELS:
        original=(ROOT/(name+".hcsnq")).read_bytes();params=fmt.decode(original)
        assert sha(ROOT/(name+".dev_features.npy"))==parity["models"][name]["features_sha256"]
        phi_dev=np.load(ROOT/(name+".dev_features.npy"),allow_pickle=False)
        phi_fit,timing=features(oracle,params,rows[fit],name+" fit features")
        a=np.column_stack((phi_fit,np.ones(len(fit))));b=np.column_stack((phi_dev,np.ones(len(dev))))
        y=rows[fit,-1].astype(np.int64);yd=rows[dev,-1].astype(np.int64);theta0=np.vstack((params["readout"],params["offset"][None]))
        residual=np.eye(10)[y]-a@theta0
        candidates={"zero_edit":theta0.copy()};grid=[];selection={}
        for mask,indices in MASKS.items():
            options=[]
            for lam in LAMBDAS:
                result=pair(a[:,indices],residual,lam);cell={"mask":mask,"lambda":lam,"common":result["common"]};weights={}
                for solver in ("ridge","adam"):
                    delta,diagnostic=result[solver];theta=theta0.copy();theta[indices]+=delta;weights[solver]=theta
                    cell[solver]={**diagnostic,"fit":metric(a@theta,y),"development":metric(b@theta,yd)}
                grid.append(cell);options.append((cell["ridge"]["development"]["logit_mse"],lam,weights,cell))
            chosen=min(enumerate(options),key=lambda v:(v[1][0],v[0]))[1]
            selection[mask]={"lambda":chosen[1],"shared_for_both_solvers":True,"adam_objective_gap":chosen[3]["adam"]["objective"]-chosen[3]["ridge"]["objective"]}
            for solver in ("ridge","adam"):candidates[solver+"_"+mask]=chosen[2][solver]
        scores={}
        for arm,theta in candidates.items():
            changed={k:v.copy() for k,v in params.items()};changed["readout"]=theta[:8];changed["offset"]=theta[8];encoded=fmt.encode(changed)
            assert encoded[:806]==original[:806]
            if arm=="zero_edit":assert encoded==original
            path=ROOT/(name+"__"+arm+".hcsnq");path.write_bytes(encoded)
            scores[arm]={"fit":metric(a@theta,y),"development":metric(b@theta,yd)}
            frozen.append({"model":name,"arm":arm,"filename":path.name,"sha256":sha(path)})
        report[name]={"feature_cost":timing,"grid":grid,"selection":selection,"frozen_scores":scores}
        print(json.dumps({"fit_finished":name,"selection":selection}),flush=True)
    write(ROOT/"FIT_DEV.json",report)
    write(ROOT/"FREEZE.json",{"schema":"hcsn.fixed-body.freeze.v1","protocol_sha256":sha(ROOT/"PROTOCOL.json"),"runner_sha256":sha(__file__),
    "parity_sha256":sha(ROOT/"PARITY.json"),"fit_report_sha256":sha(ROOT/"FIT_DEV.json"),"candidates":frozen,"official_test_opened":False,"test_history":"UNKNOWN_PRIOR_EXPOSURE_NOT_EXCLUDED"})
    print(json.dumps({"frozen_arms":len(frozen),"freeze_sha256":sha(ROOT/"FREEZE.json"),"official_test_opened":False}),flush=True)
def evaluate():
    protocol_check();f=read(ROOT/"FREEZE.json")
    assert f["protocol_sha256"]==sha(ROOT/"PROTOCOL.json") and f["fit_report_sha256"]==sha(ROOT/"FIT_DEV.json") and f["parity_sha256"]==sha(ROOT/"PARITY.json")
    for c in f["candidates"]:assert sha(ROOT/c["filename"])==c["sha256"]
    write(ROOT/"TEST_ATTEMPT.json",{"freeze_sha256":sha(ROOT/"FREEZE.json"),"time_unix":time.time(),"history":"UNKNOWN_PRIOR_EXPOSURE_NOT_EXCLUDED"})
    # First opening/acquisition of official test occurs only after all candidates are frozen.
    import urllib.request,zipfile
    url="https://archive.ics.uci.edu/static/public/81/pen%2Bbased%2Brecognition%2Bof%2Bhandwritten%2Bdigits.zip"
    with urllib.request.urlopen(url,timeout=40) as response:archive=response.read(2500001)
    assert len(archive)<=2500000
    assert hashlib.sha256(archive).hexdigest()=="1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64"
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        names=[n for n in z.namelist() if Path(n).name=="pendigits.tes"];assert len(names)==1
        raw=z.read(names[0])
    assert hashlib.sha256(raw).hexdigest()==TEST_SHA
    (ROOT/"pendigits.tes").write_bytes(raw)
    rows=np.loadtxt(io.BytesIO(raw),delimiter=",",dtype=np.int64);assert rows.shape==(3498,17);y=rows[:,-1]
    oracle=module("hcsn_study_oracle",ROOT/"numpy_oracle.py");fmt=module("hcsn_study_format",ROOT/"model_format.py")
    report={"history":"UNKNOWN_PRIOR_EXPOSURE_NOT_EXCLUDED","fresh_blind_claim":False,"source":url,"test_sha256":TEST_SHA,"models":{}}
    for name in MODELS:
        original=(ROOT/(name+".hcsnq")).read_bytes();params=fmt.decode(original);phi,timing=features(oracle,params,rows,name+" official test")
        scores={};correct={}
        for c in f["candidates"]:
            if c["model"]!=name:continue
            encoded=(ROOT/c["filename"]).read_bytes();assert encoded[:806]==original[:806]
            p=fmt.decode(encoded);logits=phi@p["readout"]+p["offset"];scores[c["arm"]]=metric(logits,y);correct[c["arm"]]=logits.argmax(1)==y
        paired={}
        for mask in MASKS:
            a,b=correct["ridge_"+mask],correct["adam_"+mask]
            paired[mask]={"ridge_only_correct":int(np.sum(a&~b)),"adam_only_correct":int(np.sum(b&~a)),"both_correct":int(np.sum(a&b)),"both_wrong":int(np.sum(~a&~b))}
        report["models"][name]={"scores":scores,"paired":paired,"feature_cost":timing}
    write(ROOT/"TEST_RESULT.json",report)
    print(json.dumps({"test_evaluated_once":True,"result_sha256":sha(ROOT/"TEST_RESULT.json"),"models":report["models"]}),flush=True)
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("stage",choices=("prepare","qualify","fit-dev","evaluate"))
    stage=parser.parse_args().stage
    {"prepare":prepare,"qualify":qualify,"fit-dev":fit_dev,"evaluate":evaluate}[stage]()
