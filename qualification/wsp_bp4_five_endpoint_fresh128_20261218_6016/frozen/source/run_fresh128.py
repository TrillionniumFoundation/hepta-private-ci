"""One immutable prospective exploratory128 evaluation. No training or redraw.
Run only after protocol/code/model publication and resource ownership are verified.
"""
from pathlib import Path
import os,time
BOOT_WALL=time.monotonic()
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):os.environ[k]="1"
import argparse,copy,datetime,gzip,hashlib,io,json,math,resource,shutil,sys,tarfile,traceback
from fractions import Fraction as F
import numpy as np
import scipy
from scipy.linalg import expm  # Load the same SciPy numerical images before profile binding.
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"inputs/vendor"));sys.path.insert(0,str(ROOT/"support"))
from original import load_context
from fixed_value_core import prepare_law,evaluate
from proposal_adapter import original_single_proposal,sample
from numeric_profile import RoundingGuard,observe
from stats_descriptive import pack_fraction,unpack_fraction,summarize
from tensor_io import from_safetensors
EXPECTED_ARMS=['parent','robust_f32','matched_bp4_f32','new_direct_f32','new_autograd_f32']
ROOT_FLOOR_ARMS=('matched_bp4_f32','new_direct_f32','new_autograd_f32')
REPORT_ARMS=EXPECTED_ARMS
PAIRWISE=(('direct_minus_autograd','new_direct_f32','new_autograd_f32'),
          ('direct_minus_BP4','new_direct_f32','matched_bp4_f32'),
          ('autograd_minus_BP4','new_autograd_f32','matched_bp4_f32'),
          ('direct_minus_parent','new_direct_f32','parent'),
          ('direct_minus_robust','new_direct_f32','robust_f32'),
          ('autograd_minus_parent','new_autograd_f32','parent'),
          ('autograd_minus_robust','new_autograd_f32','robust_f32'),
          ('BP4_minus_parent','matched_bp4_f32','parent'),
          ('BP4_minus_robust','matched_bp4_f32','robust_f32'))

def jsonable(x):
    if isinstance(x,np.ndarray):return x.tolist()
    if isinstance(x,np.generic):return x.item()
    if isinstance(x,(F,Path)):return str(x)
    raise TypeError(type(x))
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False,default=jsonable).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def syncdir(p):
    fd=os.open(p,os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
def save_bytes(p,b):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
    syncdir(p.parent)
    return {"bytes":len(b),"sha256":sha(b)}
def save(p,x,z=False):
    b=canonical(x)+b"\n"
    return save_bytes(p,gzip.compress(b,mtime=0) if z else b)
def write_npz(p,**arrays):
    memory=io.BytesIO();np.savez_compressed(memory,**arrays);return save_bytes(p,memory.getvalue())
def exact_value_table(values):
    lookup={};table=[];indices={}
    for name,row in values.items():
        encoded=[]
        for v in row:
            if type(v) is not F:raise TypeError("all values are exact Fractions")
            if v not in lookup:lookup[v]=len(table);table.append(pack_fraction(v))
            encoded.append(lookup[v])
        indices[name]=np.asarray(encoded,dtype=np.uint32)
    # Complete identity validation of the lossless rational interning format.
    for name,row in values.items():
        if any(unpack_fraction(table[int(i)])!=v for i,v in zip(indices[name],row)):raise RuntimeError("exact value encoding mismatch")
    return {"schema":"interned-exact-fraction-values-v1","encoding":"[hex signed numerator, hex positive denominator]","table":table},indices

def archive_world(directory,target,byte_cap):
    files=sorted(p for p in directory.rglob("*") if p.is_file())
    manifest=[{"path":str(p.relative_to(directory)),"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())} for p in files]
    save(directory/"WORLD_CONTENT_MANIFEST.json",{"files":manifest})
    with target.open("xb") as f:
        with gzip.GzipFile(fileobj=f,mode="wb",mtime=0) as gz:
            with tarfile.open(fileobj=gz,mode="w") as tar:
                for p in sorted(directory.rglob("*")):
                    if not p.is_file():continue
                    info=tar.gettarinfo(str(p),arcname=str(p.relative_to(directory)))
                    info.uid=info.gid=0;info.uname=info.gname="";info.mtime=0;info.mode=0o600
                    with p.open("rb") as src:tar.addfile(info,src)
        f.flush();os.fsync(f.fileno())
    if target.stat().st_size>byte_cap:raise RuntimeError("one world archive exceeds declared cap")
    with tarfile.open(target,"r:gz") as tar:
        entries=tar.getmembers()
        if len(entries)!=len(manifest)+1 or any(not x.isfile() for x in entries):raise RuntimeError("world archive extent")
        for item in manifest:
            b=tar.extractfile(item["path"]).read()
            if len(b)!=item["bytes"] or sha(b)!=item["sha256"]:raise RuntimeError("world archive roundtrip")
    ident={"path":target.name,"bytes":target.stat().st_size,"sha256":sha(target.read_bytes())}
    # Only the task's fully verified duplicate scratch files are removed.
    shutil.rmtree(directory)
    return ident

def main(args):
    pbytes=(ROOT/"PROTOCOL_FROZEN.json").read_bytes()
    if sha(pbytes)!=args.expected_protocol_sha256:raise ValueError("protocol pin")
    protocol=json.loads(pbytes);arms=protocol["arms"];models={}
    if arms!=EXPECTED_ARMS or protocol["fixed_output_relative"]!="run":raise ValueError("fixed arms/output contract")
    if str(ROOT)!=protocol["fixed_root"]:raise ValueError("resolved original working root")
    if protocol["statistical_status"]["new_alpha_allocated"]!="0":raise ValueError("exploratory only")
    spans={k:F(v) for k,v in protocol["support_radius"].items()}
    if spans!={"iid":F(101,40)+F(1,2**48),"ood":F(61,20)+F(1,2**48)}:raise ValueError("proved support constants")
    out=(ROOT/"run").resolve()
    if Path(args.output).resolve()!=out:raise ValueError("this protocol permits only its fixed output directory")
    launch=json.loads((ROOT/"LAUNCH_INTENT.private.json").read_text())
    if launch["protocol_sha256"]!=sha(pbytes) or launch["request_id"]!=protocol["request_id"] or launch["supervisor_pid"]!=os.getppid():
        raise ValueError("original local supervisor identity")
    save(ROOT/"SCIENTIFIC_RUN_CLAIM.private.json",{"request_id":protocol["request_id"],"protocol_sha256":sha(pbytes),
        "utc":stamp(),"single_invocation_for_this_bundle_directory":True,
        "scope":"Cross-host copied-bundle replay additionally requires the external original request owner and idempotency registry."})
    out.mkdir(exist_ok=False)
    start_cpu=time.process_time();count={};calls=0;states_total=0;world_reports=[];archives=[];tape_started=False
    def budget():
        if time.monotonic()-BOOT_WALL>protocol["limits"]["science_wall_seconds"]:raise RuntimeError("scientific wall budget")
        if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024>protocol["limits"]["rss_bytes"]:raise RuntimeError("scientific RSS budget")
    try:
        manifest=json.loads((ROOT/"INPUT_MANIFEST.json").read_text())
        if sha((ROOT/"INPUT_MANIFEST.json").read_bytes())!=protocol["input_manifest_sha256"]:raise ValueError("input manifest identity")
        for item in manifest["files"]:
            b=(ROOT/item["path"]).read_bytes()
            if len(b)!=item["bytes"] or sha(b)!=item["sha256"]:raise ValueError("input identity: "+item["path"])
        for rel,pin in {**protocol["source_pins"],**protocol["declaration_pins"]}.items():
            if sha((ROOT/rel).read_bytes())!=pin:raise ValueError("source identity: "+rel)
        if shutil.disk_usage(out).free<protocol["limits"]["minimum_free_bytes"]:raise RuntimeError("initial free disk budget")
        guard=RoundingGuard();profile=observe(np,scipy,guard)
        frozen_profile=(ROOT/"NUMERIC_PROFILE_FROZEN.json").read_bytes()
        if sha(frozen_profile)!=protocol["numeric_profile_sha256"]:raise ValueError("frozen numerical profile identity")
        if canonical(profile)!=canonical(json.loads(frozen_profile)):raise RuntimeError("actual numerical profile differs from pre-entropy freeze")
        save(out/"NUMERIC_PROFILE_BEFORE_ENTROPY.json",profile)
        prepbytes=(ROOT/"ARMS_PREPARED.json").read_bytes()
        if sha(prepbytes)!=protocol["arms_prepared_sha256"]:raise ValueError("prepared arm mapping identity")
        prep=json.loads(prepbytes)
        if set(prep["arms"])!=set(EXPECTED_ARMS):raise ValueError("complete arm mapping")
        input_index={x["path"]:x for x in manifest["files"]}
        if len(input_index)!=len(manifest["files"]):raise ValueError("unique input manifest paths")
        template=json.loads(gzip.decompress((ROOT/"inputs/parent_template.private.json.gz").read_bytes()))
        for arm in arms:
            m=prep["arms"][arm]
            if m["path"]!="inputs/models/"+arm+".safetensors":raise ValueError("fixed model location")
            item=input_index[m["path"]]
            if (m["sha256"],m["bytes"])!=(item["sha256"],item["bytes"]):raise ValueError("arm/manifest mapping disagreement")
            raw=(ROOT/m["path"]).read_bytes()
            if sha(raw)!=m["sha256"]:raise ValueError("frozen arm identity")
            model=from_safetensors(template,ROOT/m["path"],m["sha256"])
            if sha(canonical(model))!=m["canonical_sha256"]:raise ValueError("canonical frozen arm identity")
            models[arm]=model
        for arm in ("new_direct_f32","new_autograd_f32"):
            ref=models["matched_bp4_f32"]["network"];candidate=models[arm]["network"]
            for field in ("w1","b1"):
                if not np.array_equal(np.asarray(ref[field],np.float64).view(np.uint64),np.asarray(candidate[field],np.float64).view(np.uint64)):
                    raise ValueError("fixed BP4 body words")
            for field in ("w2","b2"):
                if not np.array_equal(np.asarray(ref[field][3],np.float64).view(np.uint64),np.asarray(candidate[field][3],np.float64).view(np.uint64)):
                    raise ValueError("fixed BP4 Belief words")
        parent=models["parent"]
        for model in models.values():
            if canonical({k:v for k,v in model.items() if k!="network"})!=canonical({k:v for k,v in parent.items() if k!="network"}):raise ValueError("shared physical law required")
        pinrows=json.loads((ROOT/"inputs/original_sources/ORIGINAL_SOURCE_PINS.json").read_text())
        pins={k:{q:v[q] for q in ("bytes","sha256")} for k,v in pinrows.items()}
        ctx,Actor,planning,law_graph,generator_raw=load_context(np,ROOT/"inputs/original_sources",pins,count)
        ownlaw=planning["OwnTableLaw"](ctx.NumpyPolicy(parent),ctx)
        if canonical(observe(np,scipy,guard))!=canonical(profile):raise RuntimeError("numerical images changed during context load")
        draw_one,signature,proposal_evidence=original_single_proposal(generator_raw)
        knownrows=[json.loads(x) for x in (ROOT/"inputs/known_signatures.jsonl").read_bytes().splitlines()]
        if any(type(x) is not str for x in knownrows) or len(knownrows)!=3952:raise ValueError("complete fixed exposure list")
        known=frozenset(knownrows)
        if len(known)!=3952:raise ValueError("unique fixed exposure count")
        hashes=(ROOT/"inputs/known_sha256.bin").read_bytes()
        if hashes!=b"".join(hashlib.sha256(s.encode()).digest() for s in knownrows):raise ValueError("full historical SHA bijection")
        save(out/"RUN_IDENTITY_BEFORE_ENTROPY.json",{"request_id":protocol["request_id"],"utc":stamp(),
            "protocol_sha256":sha(pbytes),"input_manifest_sha256":protocol["input_manifest_sha256"],
            "arms_prepared_sha256":sha((ROOT/"ARMS_PREPARED.json").read_bytes()),"proposal":proposal_evidence,
            "known_signatures":3952,"numerical_profile_sha256":sha((out/"NUMERIC_PROFILE_BEFORE_ENTROPY.json").read_bytes()),
            "source_pins":protocol["source_pins"],"candidate_selection_closed":True})
        budget();guard.check()
        # An intent is durable BEFORE the only os.urandom call. This runner
        # rejects every existing output directory, including an incomplete intent.
        save(out/"ENTROPY_INTENT.json",{"request_id":protocol["request_id"],"utc":stamp(),
            "bytes":131072,"protocol_sha256":sha(pbytes),"fresh_random_calls_allowed":1,
            "incomplete_intent_policy":"Abort; never infer missing tape permits a redraw."})
        tape_started=True;tape=os.urandom(131072)
        tid=save_bytes(out/"ENTROPY_TAPE.private.bin",tape)
        save(out/"ENTROPY_COMPLETE.json",{**tid,"utc":stamp(),"domain_slots":4096,"seed_bits":128,
            "independent_uniform_blocks_are_system_random_source_assumption":True})
        proposal_log=out/"PROPOSALS.private.jsonl"
        with proposal_log.open("xb") as log:
            def record(row):log.write(canonical(row)+b"\n");log.flush();os.fsync(log.fileno())
            rows,sampling=sample(np,ctx,ctx.protocol,tape,known,draw_one,signature,record,budget,protocol["namespace"])
        save(out/"SAMPLING_RECEIPT.json",sampling)
        save(out/"ALL_PUBLIC_WORLDS_BEFORE_EVALUATION.private.json.gz",rows,True)
        save(out/"ALL_WORLDS_SAVED_RECEIPT.json",{"worlds":128,"Actor_calls":calls,
            "public_worlds_sha256":sha((out/"ALL_PUBLIC_WORLDS_BEFORE_EVALUATION.private.json.gz").read_bytes()),
            "before_any_Actor":calls==0,"candidate_bytes_fixed_before_entropy":True})
        save(out/"NEW_EXPOSURE_APPENDIX.private.json.gz",
             [{"signature":r["signature"],"split":r["split"],"index":r["index"]} for r in rows],True)
        work=out/"world_scratch";world_dir=out/"worlds";world_dir.mkdir()
        for row in rows:
            budget();guard.check();world_cpu=time.process_time();world_wall=time.monotonic()
            tag=row["split"]+"_"+format(row["index"],"02d");directory=work/tag;directory.mkdir(parents=True,exist_ok=False)
            current_arm=None;values={};q=[];belief=[];logits=[];mass=[];bank=[]
            public=row["public"];state_map=planning["enumerate_states"](ctx,public,True,protocol["limits"]["states_per_world"])
            states=sorted(state_map.values(),key=lambda s:s["tick"]);indices={canonical(s).decode():i for i,s in enumerate(states)}
            masks=[ctx.legal(public,s) for s in states];n=len(states);states_total+=n
            if states_total>protocol["limits"]["total_states"]:raise RuntimeError("total state cap")
            if len(indices)!=n:raise RuntimeError("complete state identity")
            root=indices[canonical(ctx.initial(public)).decode()];laws={};raws={}
            # Same graphs, terminal rewards, confusion and physical core for ALL arms.
            for name,law in (("learned",ownlaw),("independent",ctx.law)):
                oracle=ctx.Oracle(public,law,parent["confusion"])
                raw=json.loads(canonical(law_graph(ctx,public,states,indices,oracle)))
                raws[name]=raw;laws[name]=prepare_law(raw,states,masks,count)
            guard.check()
            save(directory/"INPUTS.private.json.gz",{"public":public,"states":states,"masks":masks,"root":root,"raw_laws":raws},True)
            arrays={"legal_masks":np.asarray(masks,bool)};values={};arm_report={};base_actions=None;common=None
            for arm in arms:
                current_arm=arm
                q=[];belief=[];logits=[];mass=[];bank=[];acpu=time.process_time();actor=Actor(models[arm])
                for state in states:
                    if calls%64==0:budget()
                    if calls>=protocol["limits"]["actor_calls"]:raise RuntimeError("Actor call cap")
                    calls+=1;pred=actor.predict(public,state)
                    if set(pred)!={"q","belief","logit","mass","bank"}:raise ValueError("full original prediction fields")
                    q.append(pred["q"]);belief.append(pred["belief"]);logits.append(pred["logit"]);mass.append(pred["mass"]);bank.append(pred["bank"])
                actor_cpu=time.process_time()-acpu
                q=np.asarray(q,float);belief=np.asarray(belief,float);logits=np.asarray(logits,float);mass=np.asarray(mass,float);bank=np.asarray(bank,float)
                if (q.shape!=(n,6) or belief.shape!=(n,) or logits.shape!=(n,)
                    or mass.shape!=(n,33) or bank.shape!=(n,9)
                    or not all(np.isfinite(a).all() for a in (q,belief,logits,mass,bank))):raise ValueError("finite complete prediction")
                if not np.all((belief>=0)&(belief<=1)) or not np.all(q[:,0]==0):raise ValueError("original terminal score domain")
                if common is None:
                    common=(mass.copy(),bank.copy());arrays["common_mass"]=mass;arrays["common_bank"]=bank
                elif not (np.array_equal(mass.view(np.uint64),common[0].view(np.uint64)) and np.array_equal(bank.view(np.uint64),common[1].view(np.uint64))):
                    raise ValueError("common physical representation words changed")
                if arm in ("new_direct_f32","new_autograd_f32"):
                    for field,actual in (("belief",belief),("logit",logits)):
                        if not np.array_equal(actual.view(np.uint64),arrays["matched_bp4_f32__"+field].view(np.uint64)):
                            raise ValueError("fixed BP4 Belief execution words")
                    if not np.array_equal(q[:,[0,4,5]].view(np.uint64),arrays["matched_bp4_f32__q"][:,[0,4,5]].view(np.uint64)):
                        raise ValueError("fixed BP4 terminal execution words")
                actions=np.where(np.asarray(masks,bool),q,-np.inf).argmax(axis=1).astype(int).tolist()
                if arm=="parent":base_actions=actions
                arrays[arm+"__q"]=q;arrays[arm+"__belief"]=belief;arrays[arm+"__logit"]=logits;arrays[arm+"__actions"]=np.asarray(actions,dtype=np.uint8)
                perlaw={};any_regression=False
                for name,law in laws.items():
                    v=evaluate(law,actions,count,protocol["limits"]["value_passes"],protocol["limits"]["value_state_updates"])
                    values[arm+"__"+name]=v
                    lower=F(1)-spans[row["split"]]
                    if any(x<lower or x>1 for x in v):raise ValueError("proved exact utility support violated")
                    baseline=v if arm=="parent" else values["parent__"+name];delta=[x-y for x,y in zip(v,baseline)]
                    any_regression|=any(x<0 for x in delta)
                    target=np.asarray(raws[name]["posterior"],float)
                    brier=float(np.mean((belief-target)**2+target*(1-target)))
                    if np.any((belief==0)&(target>0)) or np.any((belief==1)&(target<1)):logloss=None
                    else:
                        terms=[]
                        for pr,t in zip(belief,target):
                            terms.append(-(float(t)*math.log(float(pr)) if t else 0.)-((1-float(t))*math.log1p(-float(pr)) if t<1 else 0.))
                        logloss=float(np.mean(terms))
                    perlaw[name]={"root_value_exact":pack_fraction(v[root]),"root_delta_exact":pack_fraction(delta[root]),
                        "root_delta":float(delta[root]),"negative_states":sum(x<0 for x in delta),"positive_states":sum(x>0 for x in delta),
                        "minimum_state_delta":float(min(delta)),"maximum_state_delta":float(max(delta)),
                        "expected_brier_uniform_states":brier,"expected_logloss_uniform_states":logloss,
                        "logloss_infinite":logloss is None}
                arm_report[arm]={"laws":perlaw,"changed_actions":sum(a!=b for a,b in zip(actions,base_actions)),
                    "any_law_any_state_regression":any_regression,"full_actor_cpu_seconds":actor_cpu,"whole_arm_cpu_seconds":time.process_time()-acpu}
            pairwise={}
            for label,first,second in PAIRWISE:
                comparison={}
                for name in laws:
                    delta=[x-y for x,y in zip(values[first+"__"+name],values[second+"__"+name])]
                    comparison[name]={"root_delta_exact":pack_fraction(delta[root]),"root_delta":float(delta[root]),
                        "negative_states":sum(x<0 for x in delta),"positive_states":sum(x>0 for x in delta),
                        "minimum_state_delta":float(min(delta)),"maximum_state_delta":float(max(delta))}
                pairwise[label]={"first":first,"second":second,"laws":comparison}
            root_floor={}
            for arm in ROOT_FLOOR_ARMS:
                perlaw={}
                for name in laws:
                    floor=max(values["parent__"+name][root],values["robust_f32__"+name][root])
                    delta=values[arm+"__"+name][root]-floor
                    perlaw[name]={"floor_exact":pack_fraction(floor),"margin_exact":pack_fraction(delta),
                        "margin":float(delta),"below_floor":delta<0}
                root_floor[arm]=perlaw
            guard.check();budget()
            table,vi=exact_value_table(values);save(directory/"EXACT_VALUE_TABLE.private.json.gz",table,True)
            write_npz(directory/"EXACT_VALUE_INDICES.private.npz",**vi)
            write_npz(directory/"FULL_FORWARD.private.npz",**arrays)
            report={"split":row["split"],"index":row["index"],"proposal_slot":row["proposal_slot"],"states":n,"root":root,
                "signature_sha256":sha(row["signature"].encode()),"arms":arm_report,"pairwise":pairwise,
                "fixed_endpoint_root_floors":root_floor,
                "cpu_seconds":time.process_time()-world_cpu,"wall_seconds":time.monotonic()-world_wall,
                "rounding_guard_after_world":guard.check()}
            save(directory/"WORLD_RESULT.private.json",report)
            item=archive_world(directory,world_dir/(tag+".tar.gz"),protocol["limits"]["per_world_archive_bytes"])
            item["path"]="worlds/"+item["path"];archives.append(item);world_reports.append(report)
            save(out/"progress"/(tag+".json"),{"completed_worlds":len(world_reports),"states":states_total,"Actor_calls":calls,"archive":item})
            if sum(x["bytes"] for x in archives)>protocol["limits"]["all_world_archives_bytes"]:raise RuntimeError("complete archive total cap")
            if shutil.disk_usage(out).free<protocol["limits"]["minimum_remaining_free_bytes"]:raise RuntimeError("remaining free disk cap")
            print(json.dumps({"completed_worlds":len(world_reports),"last":tag,"Actor_calls":calls}),flush=True)
        if len(world_reports)!=128 or calls!=5*states_total:raise RuntimeError("all worlds and five full Actor passes required")
        summary={}
        for split in ("iid","ood","all"):
            subset=[w for w in world_reports if split=="all" or w["split"]==split]
            nworlds=128 if split=="all" else 64
            span=spans["ood"] if split=="all" else spans[split]
            if len(subset)!=nworlds:raise RuntimeError("domain sample size")
            perarm={}
            for arm in REPORT_ARMS:
                laws={}
                for name in ("independent","learned"):
                    diffs=[unpack_fraction(w["arms"][arm]["laws"][name]["root_delta_exact"]) for w in subset]
                    stat=summarize(diffs,span)
                    roots=[unpack_fraction(w["arms"][arm]["laws"][name]["root_value_exact"]) for w in subset]
                    stat["absolute_root_mean_exact"]=pack_fraction(sum(roots,F(0))/nworlds)
                    stat["absolute_root_mean"]=float(sum(roots,F(0))/nworlds)
                    stat["absolute_root_minimum_exact"]=pack_fraction(min(roots))
                    stat["absolute_root_maximum_exact"]=pack_fraction(max(roots))
                    stat["all_state_negative_count"]=sum(w["arms"][arm]["laws"][name]["negative_states"] for w in subset)
                    stat["all_state_positive_count"]=sum(w["arms"][arm]["laws"][name]["positive_states"] for w in subset)
                    stat["mean_world_brier"]=sum(w["arms"][arm]["laws"][name]["expected_brier_uniform_states"] for w in subset)/nworlds
                    losses=[w["arms"][arm]["laws"][name]["expected_logloss_uniform_states"] for w in subset]
                    stat["mean_world_logloss"]=None if any(x is None for x in losses) else sum(losses)/nworlds
                    laws[name]=stat
                failures=sum(w["arms"][arm]["any_law_any_state_regression"] for w in subset)
                perarm[arm]={"laws":laws,"any_law_any_state_regression_worlds":failures,
                    "confidence_or_admission_claim":False,
                    "changed_actions":sum(w["arms"][arm]["changed_actions"] for w in subset)}
            pairs={}
            for label,first,second in PAIRWISE:
                pair_laws={}
                for name in ("independent","learned"):
                    diffs=[unpack_fraction(w["pairwise"][label]["laws"][name]["root_delta_exact"]) for w in subset]
                    stat=summarize(diffs,span)
                    stat["all_state_negative_count"]=sum(w["pairwise"][label]["laws"][name]["negative_states"] for w in subset)
                    stat["all_state_positive_count"]=sum(w["pairwise"][label]["laws"][name]["positive_states"] for w in subset)
                    stat["any_negative_state_worlds"]=sum(w["pairwise"][label]["laws"][name]["negative_states"]>0 for w in subset)
                    pair_laws[name]=stat
                pairs[label]={"first":first,"second":second,"laws":pair_laws}
            floors={}
            for arm in ROOT_FLOOR_ARMS:
                floors[arm]={"laws":{name:summarize([unpack_fraction(w["fixed_endpoint_root_floors"][arm][name]["margin_exact"]) for w in subset],span)
                                   for name in ("independent","learned")},
                    "below_floor_any_law_worlds":sum(any(r["below_floor"] for r in w["fixed_endpoint_root_floors"][arm].values()) for w in subset)}
            summary[split]={"worlds":nworlds,"world_law_pairs":2*nworlds,"arms":perarm,
                "planned_pairwise":pairs,"fixed_endpoint_root_floors":floors}
        # Inputs remain immutable throughout the single scientific execution.
        for item in manifest["files"]:
            if sha((ROOT/item["path"]).read_bytes())!=item["sha256"]:raise ValueError("input changed during execution")
        for rel,pin in {**protocol["source_pins"],**protocol["declaration_pins"]}.items():
            if sha((ROOT/rel).read_bytes())!=pin:raise ValueError("source/declaration changed during execution")
        if sha((ROOT/"PROTOCOL_FROZEN.json").read_bytes())!=sha(pbytes):raise ValueError("protocol changed during execution")
        if canonical(observe(np,scipy,guard))!=canonical(profile):raise RuntimeError("numerical profile drift after evaluation")
        guard.check()
        save(out/"WORLD_AGGREGATES.private.json",world_reports)
        save(out/"RESULT.json",{"schema":"fit53-BP4-centered-five-endpoints-prospective-challenge128-v1","status":"COMPLETED","request_id":protocol["request_id"],
            "protocol_sha256":sha(pbytes),"source_pins":protocol["source_pins"],"input_manifest_sha256":protocol["input_manifest_sha256"],
            "samples_per_domain":64,"domains":2,"checkpoint_arms":arms,"reported_arms":REPORT_ARMS,"laws":["independent","learned"],
            "statistical_status":protocol["statistical_status"],"design_exposure":prep["design_exposure"],
            "native_ndu_admission_or_deployment":False,"summary":summary,"sampling":sampling,
            "new_entropy_calls":1,"new_world_instances":128,"new_actor_calls":calls,"complete_states":states_total,"value_cost":count,
            "original_proposal_calls":sum(x["proposals"] for x in sampling["domains"].values()),
            "accepted_world_slots":128,"unique_new_physical_signatures":sampling["unique_new_physical_signatures"],
            "world_archives":archives,"all_worlds_and_failures_retained":True,"all_input_pins_unchanged":True,
            "cpu_seconds":time.process_time()-start_cpu,"wall_seconds_including_import":time.monotonic()-BOOT_WALL,
            "selection_or_weight_adjustment_on_holdout":False,
            "scope":"Prospective exploratory finite synthetic-world challenge. Five previously fixed complete F32 checkpoints execute in the original pinned FP64 Actor. New direct and new autograd start from the same BP4 and use the same frozen protected closure and mathematical gates, with different optimization procedures. Original direct planning_gate remains false despite passing design161 quality. No tests, confidence coverage, candidate selection, weight adjustment, native admission or deployment."})
        print(json.dumps({"status":"COMPLETED","worlds":128,"Actor_calls":calls,"new_alpha":"0","native_admission_or_deployment":False}),flush=True)
    except BaseException as e:
        partial_capture_error=None
        try:
            if "directory" in locals() and directory.exists():
                if "current_arm" in locals() and current_arm is not None and len(q):
                    write_npz(directory/"PARTIAL_CURRENT_ARM_FORWARD.private.npz",
                        q=np.asarray(q),belief=np.asarray(belief),logit=np.asarray(logits),
                        mass=np.asarray(mass),bank=np.asarray(bank))
                    save(directory/"PARTIAL_CURRENT_ARM.json",{"arm":current_arm,"completed_prediction_rows":len(q),"not_a_complete_world":True})
                if "values" in locals() and values:
                    table,vi=exact_value_table(values)
                    save(directory/"PARTIAL_EXACT_VALUE_TABLE.private.json.gz",table,True)
                    write_npz(directory/"PARTIAL_EXACT_VALUE_INDICES.private.npz",**vi)
        except BaseException as capture_error:partial_capture_error=type(capture_error).__name__+": "+str(capture_error)
        record={"schema":"fresh128-failed-execution-v1","status":"FAILED","request_id":protocol["request_id"],"utc":stamp(),
            "error_type":type(e).__name__,"error":str(e),"traceback":traceback.format_exc(),
            "protocol_sha256":sha(pbytes),"entropy_intent_started":tape_started,"no_redraw":True,"no_world_skipped_or_replaced":True,
            "complete_worlds":len(world_reports),"Actor_calls":calls,"complete_states_so_far":states_total,"value_cost":count,
            "world_archives":archives,"cpu_seconds":time.process_time()-start_cpu,"wall_seconds":time.monotonic()-BOOT_WALL,
            "new_alpha_allocated":"0","native_ndu_admission_or_deployment":False,"partial_files_preserved":True,
            "partial_capture_error":partial_capture_error}
        save(out/"FAILURE.json",record)
        if not (out/"RESULT.json").exists():save(out/"RESULT.json",record)
        print(json.dumps({"status":"FAILED","error_type":type(e).__name__,"error":str(e),"complete_worlds":len(world_reports)}),flush=True)
        raise
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--output",required=True);a.add_argument("--expected-protocol-sha256",required=True);main(a.parse_args())

