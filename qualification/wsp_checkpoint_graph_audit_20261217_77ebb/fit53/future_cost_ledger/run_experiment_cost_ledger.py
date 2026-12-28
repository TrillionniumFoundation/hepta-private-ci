"""Fresh full-forward fit53 experiment; private source checkpoint stays read-only.
Recovered from retained tool inputs after the transient /tmp filesystem reset.
Frozen protocol and original source hashes are unchanged. No fresh world had run.
"""
from pathlib import Path
import os
for _k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[_k]="1"
import argparse,copy,datetime,gzip,hashlib,json,secrets,sys,time
from fractions import Fraction as F
from types import SimpleNamespace
import numpy as np
import scipy
from scipy.linalg import expm
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"vendor"))
from original import load_context,definitions
from fixed_value_core import prepare_law,evaluate as exact_values
from upstream_linear_patch import nullspace_linear_patch

def jsonable(x):
    if isinstance(x,np.ndarray):return x.tolist()
    if isinstance(x,np.generic):return x.item()
    if isinstance(x,(F,Path)):return str(x)
    raise TypeError(type(x))
def canonical(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False,default=jsonable).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def syncdir(p):
    fd=os.open(p,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def save(p,x,zipped=False):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    b=canonical(x)+b"\n"
    if zipped:b=gzip.compress(b,mtime=0)
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    syncdir(p.parent)
    return dict(bytes=len(b),sha256=sha(b))
def read(p):
    p=Path(p);b=p.read_bytes()
    return json.loads(gzip.decompress(b) if p.suffix==".gz" else b)
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def head(model):return np.c_[np.asarray(model["network"]["w2"],dtype=float),np.asarray(model["network"]["b2"],dtype=float)]
def model_with_delta(model,delta):
    assert delta.shape==(4,49) and np.isfinite(delta).all()
    out=copy.deepcopy(model);theta=head(model)+delta
    out["network"]["w2"]=theta[:,:48].tolist();out["network"]["b2"]=theta[:,48].tolist()
    restored=copy.deepcopy(out)
    restored["network"]["w2"]=model["network"]["w2"];restored["network"]["b2"]=model["network"]["b2"]
    assert restored==model and np.linalg.norm(delta)<=4.+1e-10
    return out

class Runner:
    def __init__(self):
        self.protocol=read(ROOT/"PROTOCOL_FROZEN.json")
        receipt=read(ROOT/"PROTOCOL_FREEZE_RECEIPT.json")
        assert sha((ROOT/"PROTOCOL_FROZEN.json").read_bytes())==receipt["protocol_sha256"]
        b=Path(self.protocol["parent"]).read_bytes()
        assert sha(b)==self.protocol["parent_gzip_sha256"]
        self.model=json.loads(gzip.decompress(b))
        assert sha(canonical(self.model))==self.protocol["parent_canonical_sha256"]
        self.theta=head(self.model)
        pins=read(ROOT/"original_sources/ORIGINAL_SOURCE_PINS.json")
        self.pins={k:{q:v[q] for q in ("bytes","sha256")} for k,v in pins.items()}
        self.cost={};self.cpu=time.process_time();self.wall=time.perf_counter()
        self.ctx,self.Actor,self.planning,self.law_graph,self.generator_raw=load_context(np,ROOT/"original_sources",self.pins,self.cost)
        self.source_context_timing=dict(cpu_seconds=time.process_time()-self.cpu,wall_seconds=time.perf_counter()-self.wall)
        self.baseactor=self.Actor(self.model)
        self.markov_key=definitions((ROOT/"original_sources/planning.py").read_bytes(),("markov_key",),
            {"canonical":lambda x:canonical(x).decode()},str(ROOT/"original_sources/planning.py"))["markov_key"]
        self.ownlaw=self.planning["OwnTableLaw"](self.ctx.NumpyPolicy(self.model),self.ctx)
        self.domain=self.ctx.protocol;self.count={}
        self.signature=lambda p:json.dumps({k:v for k,v in p.items() if k not in ("id","packets","packet_sha256")},sort_keys=True,separators=(",",":"))
        self.catalogue=self.load_catalogue();self.known=set(self.catalogue)
        self.counter=dict(full_actor_predict_calls=0,representation_feature_calls=0,complete_states_enumerated=0,worlds_prepared=0)
        self.initialization_timing=dict(cpu_seconds=time.process_time()-self.cpu,wall_seconds=time.perf_counter()-self.wall)
        self.preparation_ledger=[]

    def cost_ledger(self):
        """Snapshot completed shared work; timings are nested, not additive."""
        return dict(schema="hepta-fit53-cost-ledger-v1",
            source_context_counters=dict(self.cost),
            source_context_timing=dict(self.source_context_timing),
            initialization_timing=dict(self.initialization_timing),
            world_preparation=[dict(row) for row in self.preparation_ledger],
            scope=dict(
                process_totals="Existing total_cpu_seconds/total_wall_seconds start after protocol, parent and source-pin reads and before load_context. They exclude imports, wrapper startup and outer archive creation.",
                source_context="One original load_context call. Its timing and counters are included in initialization and process totals.",
                initialization="From the process timer origin through context/Actor/law/catalogue setup; included in process totals.",
                world_preparation="Enumeration, both law graphs, optional training features/targets, and input serialization. The timer ends before preparation-ledger serialization itself; all are included in process totals.",
                scoring="Per-world score timers include all supplied models and both law recurrences; score timers exclude world preparation.",
                shared_work="Context, graphs, features and probes are shared across candidate families and must not be charged once per family.",
                fitting="candidate_fitting.json reports fit-section timers. Quadratic setup is outside those timers; exact-section eigendecompositions also supply gradient step sizes.",
                budget="Eight validation candidates per family is not equal total wall/CPU/FLOP, LLM or full-model-training budget.",
                additive="Nested timing fields must not be summed. Completed world preparation entries omit preparations that failed before their ledger write."))

    def load_catalogue(self):
        p=ROOT/"SIGNATURES.jsonl"
        if not p.exists():return set()
        b=p.read_bytes()
        assert len(b)==1811235 and sha(b)=="cf63a58f54d34e75135f43472273f3770c1fcbd4b31c74078acb55e15990ad11"
        rows=[json.loads(line) for line in b.splitlines()];values=[]
        for row in rows:
            if isinstance(row,str):values.append(row)
            elif "signature" in row:values.append(row["signature"])
            elif "public" in row:values.append(self.signature(row["public"]))
            else:raise ValueError("unexpected catalogue row fields: "+str(list(row)))
        assert len(set(values))==3376
        return set(values)

    def entropy(self,phase):
        p=ROOT/"results"/(phase+"_entropy.json")
        if p.exists():return read(p)["seed"]
        seed=secrets.randbits(128)
        save(p,dict(seed=seed,utc=stamp(),phase=phase,redraw_allowed=False,protocol_sha256=sha((ROOT/"PROTOCOL_FROZEN.json").read_bytes())))
        return seed

    def generate(self,phase,n,seed):
        gen=definitions(self.generator_raw,("schedule_signature","generate_schedules"),
            {"json":json,"read_gzip":lambda _:[]},str(ROOT/"original_sources/run_kaggle_holdout.py"))
        d=dict(iid_domain=self.domain["train_domain"],ood_domain=self.domain["ood_domain"],
            prior_distances=self.domain["prior_distances"],seed=seed,ood_seed_offset=1000000007,
            namespace="wsp77ebb_fit53_"+phase,worlds_per_split=n)
        # The two original history reads are empty shims, explicitly replaced
        # by the complete pinned physical-signature catalogue checked below.
        rows=gen["generate_schedules"]({"schedule":d},self.ctx,[],[],SimpleNamespace(SOURCE=ROOT/"unused_history_marker"))
        for row in rows:
            s=self.signature(row["public"])
            if s in self.known:raise RuntimeError("physical duplicate; no redraw")
            self.known.add(s)
        save(ROOT/"results"/(phase+"_worlds.json"),rows)
        return rows

    def prepare_world(self,row,phase,index,need_features=False):
        cpu=time.process_time();wall=time.perf_counter();public=row["public"]
        sm=self.planning["enumerate_states"](self.ctx,public,True,self.protocol["state_cap"])
        states=sorted(sm.values(),key=lambda s:s["tick"])
        keys=[canonical(s).decode() for s in states];indices={k:i for i,k in enumerate(keys)}
        masks=[self.ctx.legal(public,s) for s in states]
        root=indices[canonical(self.ctx.initial(public)).decode()];laws={};raws={}
        for name,law in (("learned",self.ownlaw),("independent",self.ctx.law)):
            oracle=self.ctx.Oracle(public,law,self.model["confusion"])
            raw=json.loads(canonical(self.law_graph(self.ctx,public,states,indices,oracle)))
            raws[name]=raw;laws[name]=prepare_law(raw,states,masks,self.count)
        world=dict(public=public,states=states,masks=masks,laws=laws,raws=raws,root=root,split=row["split"],index=index)
        if need_features:
            h=[];xs=[];mass=[];bank=[];p=[];pred=[]
            for s in states:
                m,b,pub=self.baseactor.represent(public,s);x=np.r_[pub,m,b]
                hidden=np.tanh(self.baseactor.network["w1"]@x+self.baseactor.network["b1"])
                xs.append(x);h.append(np.r_[hidden,1.]);mass.append(m);bank.append(b)
                p.append(raws["learned"]["posterior"][len(p)]);pred.append(self.baseactor.predict(public,s))
                self.counter["representation_feature_calls"]+=1;self.counter["full_actor_predict_calls"]+=1
            world.update(features=np.asarray(h),inputs=np.asarray(xs),mass=np.asarray(mass),bank=np.asarray(bank),
                own_posterior=np.asarray(p),baseline_predictions=pred)
            world["optimal_q"],world["optimal_values"]=self.optimal(laws["learned"])
        save(ROOT/"results"/phase/f"world_{index:02d}_inputs.json.gz",
            dict(public=public,states=states,masks=masks,root=root,raw_laws=raws),True)
        self.counter["complete_states_enumerated"]+=len(states);self.counter["worlds_prepared"]+=1
        world["preparation"]=dict(cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall,
            states=len(states),features_requested=bool(need_features))
        preparation=dict(phase=phase,index=index,world_id=public["id"],split=row["split"],**world["preparation"])
        self.preparation_ledger.append(preparation)
        save(ROOT/"results"/phase/f"world_{index:02d}_preparation.json",preparation)
        return world

    @staticmethod
    def optimal(law):
        n=law["n"];vs=[F(0)]*n;qs=np.zeros((n,6))
        for i in reversed(range(n)):
            q=list(law["rewards"][i])
            for a in (1,2,3):
                if law["masks"][i][a]:q[a]=sum((p*(vs[c]-fee) for p,c,fee in law["edges"][i][a]),F(0))
            vs[i]=max(q[a] for a in range(6) if law["masks"][i][a]);qs[i]=list(map(float,q))
        return qs,np.asarray(list(map(float,vs)))

    def score(self,w,models,phase,label):
        cpu=time.process_time();wall=time.perf_counter();masks=np.asarray(w["masks"],bool)
        arrays={};reports={};base_values={};base_mass=base_bank=None
        for name,model in models.items():
            actor=self.Actor(model);q=[];b=[];m=[];bank=[];logit=[]
            for state in w["states"]:
                pred=actor.predict(w["public"],state)
                q.append(pred["q"]);b.append(pred["belief"]);m.append(pred["mass"]);bank.append(pred["bank"]);logit.append(pred["logit"])
                self.counter["full_actor_predict_calls"]+=1
            q=np.asarray(q);b=np.asarray(b);m=np.asarray(m);bank=np.asarray(bank)
            assert np.isfinite(q).all() and np.isfinite(m).all() and np.isfinite(bank).all()
            assert np.max(np.abs(q[:,4]+q[:,5]))==0.
            if base_mass is None:base_mass,base_bank=m,bank
            else:assert np.array_equal(base_mass,m) and np.array_equal(base_bank,bank)
            actions=np.where(masks,q,-np.inf).argmax(1).tolist()
            arrays[name+"_q"]=q;arrays[name+"_belief"]=b;arrays[name+"_logit"]=np.asarray(logit);arrays[name+"_actions"]=actions
            ar={}
            for lawname,law in w["laws"].items():
                vals=exact_values(law,actions,self.count,100000,1000000000)
                if name=="no_edit":base_values[lawname]=vals
                delta=[v-old for v,old in zip(vals,base_values[lawname])]
                arrays[name+"_"+lawname+"_values"]=np.asarray([float(v) for v in vals])
                ar[lawname]=dict(root_utility=float(vals[w["root"]]),root_utility_exact=str(vals[w["root"]]),
                    root_delta=float(delta[w["root"]]),all_state_min_delta=float(min(delta)),
                    all_state_negative_count=sum(v<0 for v in delta),
                    changed_actions=int(np.count_nonzero(np.asarray(actions)!=arrays["no_edit_actions"])),
                    belief_brier=float(np.mean((b-np.asarray(w["raws"][lawname]["posterior"]))**2)))
            reports[name]=ar
        arrays.update(parent_mass=base_mass,parent_bank=base_bank)
        p=ROOT/"results"/phase/f"world_{w['index']:02d}_{label}_forwards.npz";p.parent.mkdir(parents=True,exist_ok=True)
        if p.exists():raise FileExistsError(p)
        np.savez_compressed(p,**arrays)
        out=dict(world_id=w["public"]["id"],split=w["split"],full_states=len(w["states"]),laws=reports,
            preparation=dict(w["preparation"]),
            cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall,
            forward_archive=dict(path=str(p.relative_to(ROOT)),sha256=sha(p.read_bytes())))
        save(ROOT/"results"/phase/f"world_{w['index']:02d}_{label}_results.json",out)
        return out

    def diagnostics(self,train):
        n=self.baseactor.network
        def spectrum(a):
            s=np.linalg.svd(a,compute_uv=False);tol=s[0]*max(a.shape)*np.finfo(float).eps
            return dict(shape=list(a.shape),finite=bool(np.isfinite(a).all()),l2=float(np.linalg.norm(a)),
                singular_values=s.tolist(),numerical_rank=int(np.count_nonzero(s>tol)),
                condition=float(s[0]/s[-1]) if s[-1]>0 else None)
        report=dict(network={k:spectrum(v.reshape(1,-1) if v.ndim==1 else v) for k,v in n.items()},
            core={},weights_count=sum(v.size for v in n.values()))
        for drive,q0 in self.model["core"]["generators"].items():
            q=np.asarray(q0);off=q-np.diag(np.diag(q));ev=np.linalg.eigvals(q)
            tables=[r for r in self.model["core"]["tables"] if r["drive"]==int(drive)]
            report["core"][drive]=dict(rowsum_max=float(np.max(np.abs(q.sum(1)))),offdiag_min=float(off.min()),
                diag_max=float(np.max(np.diag(q))),positive_eigen_real_max=float(ev.real.max()),
                zero_eigen_count=int(np.count_nonzero(abs(ev)<1e-8)),
                tables=[dict(dt=r["dt"],rowsum_max=float(np.max(np.abs(np.asarray(r["matrix"]).sum(1)-1))),
                    min=float(np.min(r["matrix"])),expm_stored_max=float(np.max(np.abs(expm(float(r["dt"])*q)-r["matrix"])))) for r in tables])
        if train:
            X=np.concatenate([w["inputs"] for w in train]);H=np.concatenate([w["features"] for w in train])
            mass=np.concatenate([w["mass"] for w in train]);bank=np.concatenate([w["bank"] for w in train])
            ps=np.concatenate([w["own_posterior"] for w in train])
            belief=np.concatenate([[p["belief"] for p in w["baseline_predictions"]] for w in train])
            q=np.concatenate([[p["q"] for p in w["baseline_predictions"]] for w in train])
            target=np.concatenate([w["optimal_q"] for w in train]);mask=np.concatenate([w["masks"] for w in train])
            z=X@n["w1"].T+n["b1"];logit=np.log(np.clip(ps,1e-12,1-1e-12)/np.clip(1-ps,1e-12,1-1e-12))
            residual=logit-H@self.theta[3];ls=np.linalg.lstsq(H,residual,rcond=None)[0];err=H@ls-residual
            report["full_forward_training"]=dict(worlds=len(train),states=len(H),inputs=spectrum(X),augmented_hidden=spectrum(H),
                tanh_abs_z_gt3_fraction=float(np.mean(np.abs(z)>3)),
                tanh_derivative_below_1e3_fraction=float(np.mean(1-np.tanh(z)**2<1e-3)),
                bank_deadline_posterior_max_error=float(np.max(np.abs(bank[:,7]-ps))),
                learned_belief_brier=float(np.mean((belief-ps)**2)),
                terminal_sign_disagreement_count=int(np.count_nonzero((belief>.5)!=(ps>.5))),
                terminal_q_antisymmetry_max=float(np.max(np.abs(q[:,4]+q[:,5]))),
                continuation_rmse=float(np.sqrt(np.sum(((q[:,1:4]-target[:,1:4])**2)*mask[:,1:4])/mask[:,1:4].sum())),
                mass_rowsum_max=float(np.max(np.abs(mass.sum(1)-1))),
                unrestricted_belief_linear_fit_delta_norm=float(np.linalg.norm(ls)),
                unrestricted_belief_linear_fit_rmse=float(np.sqrt(np.mean(err**2))),
                unrestricted_belief_linear_fit_max=float(np.max(np.abs(err))),
                reachability_scope="Empirical TRAIN hidden rows only; no global feasibility or NDU optimum proof.")
            invariant=dict(markov_classes_with_multiple_charge_values=0,classes_with_action_disagreement=0,
                max_belief_span=0.,max_continuation_q_span=0.,max_target_q_span=0.,max_charge_span=0.,
                scope="Within same world and original planning.markov_key; past charges are sunk. Diagnostic only, no W1 edit or extra test arm.")
            witnesses=[]
            for w in train:
                groups={}
                for i,s in enumerate(w["states"]):groups.setdefault(self.markov_key(s),[]).append(i)
                for key,ix in groups.items():
                    charges=np.asarray([w["states"][i]["charges"] for i in ix]);span=float(np.ptp(charges))
                    if span<=1e-12:continue
                    qs=np.asarray([w["baseline_predictions"][i]["q"] for i in ix]);bs=np.asarray([w["baseline_predictions"][i]["belief"] for i in ix])
                    ms=np.asarray([w["masks"][i] for i in ix],bool);actions=np.where(ms,qs,-np.inf).argmax(1)
                    target_span=float(np.max(np.ptp(w["optimal_q"][ix],axis=0)));assert target_span<1e-10
                    invariant["markov_classes_with_multiple_charge_values"]+=1
                    invariant["classes_with_action_disagreement"]+=int(len(set(actions.tolist()))>1)
                    invariant["max_belief_span"]=max(invariant["max_belief_span"],float(np.ptp(bs)))
                    invariant["max_continuation_q_span"]=max(invariant["max_continuation_q_span"],float(np.max(np.ptp(qs[:,1:4],axis=0))))
                    invariant["max_target_q_span"]=max(invariant["max_target_q_span"],target_span)
                    invariant["max_charge_span"]=max(invariant["max_charge_span"],span)
                    if len(set(actions.tolist()))>1:witnesses.append(dict(world=w["public"]["id"],state_indices=ix,charges=charges.tolist(),actions=actions.tolist(),beliefs=bs.tolist(),target_q_span=target_span))
            report["markov_charge_invariance"]=invariant
            save(ROOT/"results/train_charge_invariance_witnesses.json",witnesses)
            np.savez_compressed(ROOT/"results/train_full_features.npz",inputs=X,hidden=H,own_posterior=ps,baseline_belief=belief,optimal_q=target,legal=mask)
        return report

    def probes(self,train,seed):
        rng=np.random.default_rng(seed);groups=[];archive={};clips=0
        for j in range(4):
            ks=[];rs=[];bs=[];refs=[]
            for w in train:
                valid=np.arange(len(w["states"])) if j==3 else np.flatnonzero(np.asarray(w["masks"])[:,j+1])
                picked=rng.choice(valid,min(16,len(valid)),replace=False);other=np.setdiff1d(valid,picked)
                bg=rng.choice(other,min(8,len(other)),replace=False);k=w["features"][picked];kb=w["features"][bg]
                if j==3:
                    p=w["own_posterior"][picked];clips+=int(np.count_nonzero((p<1e-12)|(p>1-1e-12)))
                    p=np.clip(p,1e-12,1-1e-12);target=np.log(p/(1-p))
                else:target=w["optimal_q"][picked,j+1]
                ks.append(k);rs.append(target-k@self.theta[j]);bs.append(kb)
                refs.append(dict(world=w["public"]["id"],edit=picked.tolist(),background=bg.tolist()))
            K=np.concatenate(ks);r=np.concatenate(rs);B=np.concatenate(bs);assert len(K)>0 and len(B)>0
            A=(K.T@K/len(K)+B.T@B/len(B))/4.;g=(K.T@r/len(K))/4.
            groups.append(dict(K=K,r=r,B=B,A=A,g=g));archive.update({f"k{j}":K,f"r{j}":r,f"b{j}":B})
            save(ROOT/"results"/f"probe_references_head{j}.json",refs)
        np.savez_compressed(ROOT/"results/train_probe_arrays.npz",**archive)
        save(ROOT/"results/probe_summary.json",dict(counts=[dict(edit=len(x["K"]),background=len(x["B"])) for x in groups],target_logit_clip_count=clips))
        return groups

    @staticmethod
    def objective(delta,groups,lam):
        return float(sum(np.mean((g["K"]@d-g["r"])**2)+np.mean((g["B"]@d)**2) for d,g in zip(delta,groups))/4.+lam*np.sum(delta**2))

    def make_candidates(self,groups,seed):
        radius=self.protocol["frobenius_radius"];rng=np.random.default_rng(seed^0xD311A);candidates={};metadata={}
        for li,lam in enumerate(self.protocol["lambdas"]):
            hs=np.array([g["A"]+lam*np.eye(49) for g in groups]);bs=np.array([g["g"] for g in groups])
            cpu=time.process_time();wall=time.perf_counter();eig=[np.linalg.eigh(h) for h in hs]
            def solve(mu):return np.asarray([u@((u.T@b)/(s+mu)) for (s,u),b in zip(eig,bs)])
            delta=solve(0.);mu=0.;iterations=0
            if np.linalg.norm(delta)>radius:
                lo,hi=0.,1.
                while np.linalg.norm(solve(hi))>radius:hi*=2.
                for _ in range(100):
                    mid=(lo+hi)/2
                    if np.linalg.norm(solve(mid))>radius:lo=mid
                    else:hi=mid
                    iterations+=1
                mu=hi;delta=solve(mu)
            exact=delta.copy();kkt=max(np.linalg.norm((h+mu*np.eye(49))@d-b) for h,d,b in zip(hs,delta,bs))
            assert np.linalg.norm(delta)<=radius+1e-10 and kkt<1e-9
            name=f"exact_{li}";candidates[name]=delta
            metadata[name]=dict(method="exact",lambda_=lam,objective=self.objective(delta,groups,lam),kkt_residual=float(kkt),mu=float(mu),
                secular_iterations=iterations,cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall)
            cpu=time.process_time();wall=time.perf_counter();delta=np.zeros((4,49));eta=1./max(s[-1] for s,u in eig)
            for _ in range(self.protocol["gradient_iterations"]):
                delta+=eta*(bs-np.einsum("jik,jk->ji",hs,delta))
                delta*=min(1.,radius/max(float(np.linalg.norm(delta)),1e-300))
            name=f"gradient_{li}";candidates[name]=delta
            metadata[name]=dict(method="projected_gradient",lambda_=lam,objective=self.objective(delta,groups,lam),
                steps=self.protocol["gradient_iterations"],hessian_vector_products=4*self.protocol["gradient_iterations"],
                cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall)
            cpu=time.process_time();wall=time.perf_counter();parts=[];upinfo=[]
            for g in groups:
                part=nullspace_linear_patch(g["K"],g["r"][:,None],g["B"],null_frac=.35,ridge=lam)
                parts.append(part["delta_w"][0].astype(np.float64));upinfo.append(part["diagnostics"])
            delta=np.asarray(parts);delta*=min(1.,radius/max(float(np.linalg.norm(delta)),1e-300))
            name=f"upstream_{li}";candidates[name]=delta
            metadata[name]=dict(method="upstream_nullspace",lambda_=lam,original_diagnostics=upinfo,
                objective_under_comparator_quadratic=self.objective(delta,groups,lam),
                cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall)
            cpu=time.process_time();wall=time.perf_counter();delta=rng.normal(size=(4,49));delta*=np.linalg.norm(exact)/np.linalg.norm(delta)
            name=f"random_{li}";candidates[name]=delta
            metadata[name]=dict(method="random_matched",lambda_match=lam,cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall)
        for name,d in candidates.items():metadata[name].update(delta_norm=float(np.linalg.norm(d)),changed_words=int(np.count_nonzero(d)),delta_sha256=sha(d.astype("<f8").tobytes()))
        np.savez_compressed(ROOT/"results/all_candidate_deltas.npz",**candidates);save(ROOT/"results/candidate_fitting.json",metadata)
        return candidates,metadata

    @staticmethod
    def summary(rows):
        names=list(rows[0]["laws"]);out={}
        for split in ("iid","ood","mixed"):
            group=rows if split=="mixed" else [r for r in rows if r["split"]==split];out[split]={}
            for law in ("learned","independent"):
                out[split][law]={}
                for name in names:
                    x=[r["laws"][name][law] for r in group];ds=np.array([v["root_delta"] for v in x])
                    out[split][law][name]=dict(worlds=len(group),mean_utility=float(np.mean([v["root_utility"] for v in x])),
                        mean_delta=float(ds.mean()),paired_se=float(ds.std(ddof=1)/np.sqrt(len(ds))) if len(ds)>1 else None,
                        worst_world_delta=float(ds.min()),negative_worlds=int(np.count_nonzero(ds<0)),
                        all_state_negative_count=sum(v["all_state_negative_count"] for v in x),
                        worst_state_delta=min(v["all_state_min_delta"] for v in x),
                        changed_actions=sum(v["changed_actions"] for v in x),
                        mean_belief_brier=float(np.mean([v["belief_brier"] for v in x])))
        return out

    def prepare(self):
        assert not (ROOT/"results/CANDIDATES_FROZEN.json").exists()
        train_seed=self.entropy("train");val_seed=self.entropy("validation")
        train_rows=self.generate("train",self.protocol["train_worlds_per_split"],train_seed)
        val_rows=self.generate("validation",self.protocol["validation_worlds_per_split"],val_seed)
        save(ROOT/"results/FRESHNESS.json",dict(catalogue_signatures=len(self.catalogue),known_total_after_train_validation=len(self.known),
            catalogue_sha256=sha((ROOT/"SIGNATURES.jsonl").read_bytes()) if self.catalogue else None,unknown_external_history_excluded=False))
        train=[]
        for i,row in enumerate(train_rows):
            train.append(self.prepare_world(row,"train",i,True))
            print(json.dumps(dict(stage="train_graph",world=i,states=len(train[-1]["states"]))),flush=True)
        save(ROOT/"results/CHECKPOINT_DIAGNOSTICS.json",self.diagnostics(train))
        groups=self.probes(train,train_seed);candidates,meta=self.make_candidates(groups,train_seed)
        models={"no_edit":self.model};models.update({k:model_with_delta(self.model,v) for k,v in candidates.items()});val_results=[]
        for i,row in enumerate(val_rows):
            w=self.prepare_world(row,"validation",i);val_results.append(self.score(w,models,"validation","all_candidates"))
            print(json.dumps(dict(stage="validation_full_forward",world=i,states=len(w["states"]))),flush=True)
        summary=self.summary(val_results);selected={}
        for family in ("exact","gradient","upstream","random"):
            eligible=[k for k in candidates if k.startswith(family+"_")]
            def key(name):
                cells=[summary[split][law][name]["mean_delta"] for split in ("iid","ood") for law in ("learned","independent")]
                return(min(cells),sum(cells)/4.,-np.linalg.norm(candidates[name]))
            best=max(eligible,key=key);selected[family]=dict(name=best,score=list(key(best)))
        exact=candidates[selected["exact"]["name"]];gate=selected["exact"]["score"][0]>0.
        q=exact.copy();q[3]=0.;b=exact.copy();b[:3]=0.
        arms=dict(no_edit=np.zeros((4,49)),exact_raw=exact,exact_validation_gated=exact if gate else np.zeros((4,49)),
            projected_gradient=candidates[selected["gradient"]["name"]],upstream_nullspace=candidates[selected["upstream"]["name"]],
            random_matched=candidates[selected["random"]["name"]],exact_q_only=q,exact_belief_only=b)
        np.savez_compressed(ROOT/"results/frozen_arm_deltas.npz",**arms)
        save(ROOT/"results/VALIDATION_SUMMARY.json",dict(aggregate=summary,selected=selected,gate=gate))
        identities={name:dict(delta_sha256=sha(d.astype("<f8").tobytes()),candidate_model_canonical_sha256=sha(canonical(model_with_delta(self.model,d))),
            delta_norm=float(np.linalg.norm(d))) for name,d in arms.items()}
        source_files=[ROOT/"run_experiment.py",ROOT/"PROTOCOL_FROZEN.json",ROOT/"SIGNATURES.jsonl",
            *sorted((ROOT/"vendor").glob("*.py")),*[ROOT/"original_sources"/n for n in self.pins]]
        if (ROOT/"cloud_run.py").exists():source_files.append(ROOT/"cloud_run.py")
        files={str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in source_files+
            [ROOT/"results/frozen_arm_deltas.npz",ROOT/"results/VALIDATION_SUMMARY.json"]}
        save(ROOT/"results/CANDIDATES_FROZEN.json",dict(utc=stamp(),identities=identities,files=files,selected=selected,
            validation_gate=gate,test_entropy_exists=False,cost=self.counter,exact_evaluator_cost=self.count,cost_ledger=self.cost_ledger(),
            total_cpu_seconds=time.process_time()-self.cpu,total_wall_seconds=time.perf_counter()-self.wall,
            environment=dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__)))
        print(json.dumps(dict(stage="candidate_freeze",selected=selected,gate=gate)),flush=True)

    def test(self):
        frozen=read(ROOT/"results/CANDIDATES_FROZEN.json")
        for p,expected in frozen["files"].items():assert sha((ROOT/p).read_bytes())==expected
        for phase in ("train","validation"):
            for row in read(ROOT/"results"/(phase+"_worlds.json")):self.known.add(self.signature(row["public"]))
        with np.load(ROOT/"results/frozen_arm_deltas.npz") as npz:arms={k:npz[k].copy() for k in self.protocol["test_arms"]}
        models={k:model_with_delta(self.model,d) for k,d in arms.items()}
        for name,model in models.items():assert sha(canonical(model))==frozen["identities"][name]["candidate_model_canonical_sha256"]
        seed=self.entropy("test");rows=self.generate("test",self.protocol["test_worlds_per_split"],seed);result=[]
        for i,row in enumerate(rows):
            w=self.prepare_world(row,"test",i);result.append(self.score(w,models,"test","frozen_arms"))
            print(json.dumps(dict(stage="test_full_forward",world=i,states=len(w["states"]))),flush=True)
        summary=self.summary(result)
        ds=np.array([r["laws"]["exact_raw"]["independent"]["root_utility"]-r["laws"]["projected_gradient"]["independent"]["root_utility"] for r in result])
        save(ROOT/"results/TEST_RESULTS.json",dict(aggregate=summary,worlds=result,direct_minus_gradient=dict(mean=float(ds.mean()),
            paired_se=float(ds.std(ddof=1)/np.sqrt(len(ds))),per_world=ds.tolist()),cost=self.counter,exact_evaluator_cost=self.count,cost_ledger=self.cost_ledger(),
            total_cpu_seconds=time.process_time()-self.cpu,total_wall_seconds=time.perf_counter()-self.wall,
            source_checkpoint_unchanged=sha(Path(self.protocol["parent"]).read_bytes())==self.protocol["parent_gzip_sha256"],
            test_seed_generated_after_candidate_freeze=True,ndu_acceptance_claim=False,catalogue_signatures=len(self.catalogue)))
        print(json.dumps(dict(stage="test_complete",direct_minus_gradient=float(ds.mean()),independent=summary["mixed"]["independent"])),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("phase",choices=["prepare","test","diagnostics"])
    args=parser.parse_args();runner=Runner()
    if args.phase=="prepare":runner.prepare()
    elif args.phase=="test":runner.test()
    else:save(ROOT/"results/WEIGHT_ONLY_DIAGNOSTICS.json",runner.diagnostics([]))
