"""Fixed operator checks, without downloads, target reads or training updates."""
import hashlib,json,os,pathlib,time,traceback
import numpy as np
import initial_walsh_field as f
import walsh_initial_exact_rank as rank
import natural400_input as inp
import qvi_batch as q

def exact(a,b):
    return a.shape==b.shape and a.dtype==b.dtype and a.tobytes()==b.tobytes()
def scalar(state,bar):
    return float(sum(np.sum(a*b) for a,b in zip(state.arrays(),bar.arrays())))
def dot(grad,direction):
    return float(sum(np.sum(grad[k]*direction[k]) for k in direction))
def save_json(path,value):
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with path.open("xb",buffering=0) as out:
        view=memoryview(raw)
        while view:
            done=out.write(view)
            if not done:raise OSError("JSON write made no progress")
            view=view[done:]
        os.fsync(out.fileno())
    if path.read_bytes()!=raw:raise ValueError("JSON readback")
def run(source_manifest_sha256,output):
    output=pathlib.Path(output);output.mkdir(exist_ok=False)
    start=time.monotonic();rng=np.random.default_rng(20261226);n=2
    records={};arrays={};calls={k:0 for k in ("initial_forward","physical_rollout16",
        "input_forward","initial_pullback","physical_pullback","input_pullback")}
    base={"body":rng.normal(0,.08,76),"encoded":rng.normal(0,.1,(n,5)),
      "adapter":rng.normal(0,.1,(8,6)),"embedding":rng.normal(size=(n,4,768)),
      "missing":np.array([[.2,.3,.4,.5],[.6,.5,.4,.3]]),
      "gain":np.ones((8,49),dtype="<f8"),
      "bias":rng.normal(0,.02,(8,49)),"mix":np.linspace(.15,.7,8)}
    base={k:np.asarray(v,dtype="<f8") for k,v in base.items()}
    base["embedding"]/=np.linalg.norm(base["embedding"],axis=2,keepdims=True)
    base["body"][68:76]=np.linspace(-.4,.4,8)
    bar=q.State(*(rng.normal(0,.5,s) for s in ((n,8),(n,8,40),(n,8,8),(n,8))))
    def initial(data,mode="trainable_mixture"):
        calls["initial_forward"]+=1
        call="fwd_%03d_"%calls["initial_forward"]
        arrays.update({call+"input_"+k:v.copy() for k,v in data.items()})
        owner=f.make_owner(*(data[k] for k in f.SHAPES),mode=mode)
        state,tape=f.forward(owner,*(data[k] for k in
          ("body","encoded","adapter","embedding","missing")),
          source_manifest_sha256=source_manifest_sha256)
        arrays.update({call+"state_"+str(i):v.copy() for i,v in enumerate(state.arrays())})
        arrays.update({call+"tape_"+k:getattr(tape,k).copy() for k in
          ("projected","projected_boundary","raw","mass_logits","probability","cold_mass")})
        return state,tape
    def flatten(bars):
        return {**{k:bars[k] for k in ("body","encoded","adapter","embedding","missing")},
                **bars["initial_weights"]}
    def shift(data,direction,step):
        return {k:v+step*direction[k] if k in direction else v for k,v in data.items()}
    def directional(label,data,direction,gradient,objective):
        analytic=dot(gradient,direction);rows=[]
        arrays.update({label+"_bar_"+k:v.copy() for k,v in gradient.items()})
        arrays.update({label+"_direction_"+k:v.copy() for k,v in direction.items()})
        records[label]=rows
        for step in (1e-4,5e-5):
            plus=objective(shift(data,direction,step));minus=objective(shift(data,direction,-step))
            fd=(plus-minus)/(2*step);error=abs(fd-analytic);tol=5e-9+2e-5*abs(analytic)
            rows.append({"h":step,"plus":plus,"minus":minus,"central":fd,
                         "analytic":analytic,"absolute_error":error,"tolerance":tol})
            save_json(output/("FD_"+label+"_"+str(len(rows))+".json"),rows[-1])
            if error>tol:raise AssertionError(label+" "+repr(rows[-1]))
        records[label]=rows
    try:
        # Exact dyadic probes have no rounding ambiguity in their direct sums.
        zi=((np.arange(n*3076,dtype=np.int64).reshape(n,3076)*37+11)%257)-128
        z=zi.astype("<f8")/64
        projected=f.project(z).reshape(n,392)
        reference=np.empty((n,392),dtype="<f8")
        for row in range(n):
            for r in range(392):
                value=sum(int(zi[row,k])*(-1 if (r&k).bit_count()%2 else 1)
                          for k in range(3076))
                reference[row,r]=value/4096
        bi=((np.arange(n*392,dtype=np.int64).reshape(n,392)*19+7)%129)-64
        b=bi.astype("<f8")/128
        transposed=f.project_pullback(b.reshape(n,8,49))
        transpose_reference=np.empty((n,3076),dtype="<f8")
        for row in range(n):
            for k in range(3076):
                value=sum(int(bi[row,r])*(-1 if (r&k).bit_count()%2 else 1)
                          for r in range(392))
                transpose_reference[row,k]=value/8192
        arrays.update({"projection_dyadic_input":z,"projection_actual":projected,
          "projection_direct_reference":reference,"transpose_dyadic_input":b,
          "transpose_actual":transposed,"transpose_direct_reference":transpose_reference})
        left=float(np.sum(projected*b));right=float(np.sum(z*transposed))
        records["projection_exact_dyadic"]={"natural_rows":[0,391],
          "direct_forward_words_equal":exact(projected,reference),
          "direct_transpose_words_equal":exact(transposed,transpose_reference),
          "inner_product_left":left,"inner_product_right":right,
          "integer_signed_sums_before_dyadic_scaling":True}
        save_json(output/"PROJECTION_REFERENCE.original.json",records["projection_exact_dyadic"])
        if not np.array_equal(projected,reference) or not np.array_equal(transposed,transpose_reference):
            raise AssertionError("Fixed natural-row projection direct exact dyadic reference")
        if left!=right:raise AssertionError("Exact dyadic transpose inner product")
        anchor=np.zeros((4,768),dtype="<f8");anchor[:,767]=1
        bad=np.zeros((4,768),dtype="<f8")
        bad[:,np.array([(k&4)!=0 for k in range(768)])]=float(1/np.sqrt(384))
        rank_cases=(("anchor_rank",anchor,0,1,True),
          ("anchor_margin_half",anchor,1,2,True),
          ("anchor_strict_margin_two_thirds",anchor,2,3,False),
          ("actual_word_counterexample",bad,0,1,False),
          ("synthetic_input_margin_quarter",base["embedding"][0],1,4,True))
        rank_rows=[]
        for label,embedding,pnum,pden,wanted in rank_cases:
            arrays["rank_"+label+"_input"]=embedding.copy()
            result=rank.fixed_missing_gate(embedding,margin_num=pnum,margin_den=pden)
            rank_rows.append({"label":label,"result":result,"expected_strict_positive":wanted})
            save_json(output/("RANK_"+label+".original.json"),rank_rows[-1])
            records["fixed_missing_exact_rank"]=rank_rows
            if result["positive_definite"] is not wanted:
                raise AssertionError("Predeclared exact rank/margin case "+label)
        if f.PARAMETERS!=792:raise AssertionError("Fixed new parameter count")
        cold=dict(base);cold["mix"]=np.zeros(8)
        old=q.initial_state(base["body"],base["encoded"],base["adapter"])
        cold_state,cold_tape=initial(cold,"legacy_exact")
        if not all(exact(a,b) for a,b in zip(old.arrays(),cold_state.arrays())):
            raise AssertionError("Legacy state words")
        cold_bars=f.pullback(cold_tape,bar);calls["initial_pullback"]+=1
        old_bars=q.initial_pullback(base["body"],base["encoded"],base["adapter"],old,bar)
        if not all(exact(cold_bars[k],b) for k,b in zip(("body","encoded","adapter"),old_bars)):
            raise AssertionError("Legacy pullback words")
        if any(np.any(a!=0) for a in (*cold_bars["initial_weights"].values(),
                                     cold_bars["embedding"],cold_bars["missing"])):
            raise AssertionError("Fixed legacy new paths")
        records["legacy_exact"]={"state_words_equal":True,"old3_cotangent_words_equal":True,
                                "new3_blocks_and_direct_inputs_zero":True}
        state,tape=initial(base);bars=f.pullback(tape,bar);calls["initial_pullback"]+=1
        gradient=flatten(bars)
        directions={k:rng.normal(size=v.shape)/np.sqrt(v.size) for k,v in base.items()}
        e=base["embedding"];de=directions["embedding"]
        directions["embedding"]=de-np.sum(e*de,axis=2,keepdims=True)*e
        objective=lambda data:scalar(initial(data)[0],bar)
        for name in base:directional("local_"+name,base,{name:directions[name]},gradient,objective)
        directional("local_joint",base,directions,gradient,objective)
        records["mass"]={"error":state.validate(),"minimum":float(min(a.min() for a in state.arrays()[1:])),
          "minimum_softmax":float(tape.probability.min()),
          "softmax_sum_error":float(np.max(np.abs(tape.probability.sum(2)-1))),
          "reference_logit_max_abs":float(np.max(np.abs(tape.mass_logits[:,:,-1]))),
          "free_logit_count":48}
        if records["mass"]["error"]>3e-15:raise AssertionError("Mass defect")
        qbar=np.concatenate((bar.active,bar.age,bar.escape[:,:,None]),axis=2)
        wrong=np.sum(qbar*(tape.probability-tape.cold_mass),axis=(0,2))
        omitted=float(np.max(np.abs(gradient["mix"]-wrong)))
        records["lambda_boundary_term"]={"omitted_term_max":omitted,
            "correct":gradient["mix"].tolist(),"wrong_without_boundary":wrong.tolist()}
        if omitted<1e-6:raise AssertionError("Lambda boundary term unexercised")
        for endpoint in (0.,1.):
            data=dict(base);data["mix"]=np.full(8,endpoint,dtype="<f8")
            st,tt=initial(data);pb=f.pullback(tt,bar);calls["initial_pullback"]+=1
            d=(1 if endpoint==0 else -1)*np.linspace(.2,.8,8)
            analytic=float(np.sum(pb["initial_weights"]["mix"]*d));value=scalar(st,bar);rows=[]
            records["endpoint_"+str(int(endpoint))]=rows
            arrays["endpoint_%d_mix_bar"%int(endpoint)]=pb["initial_weights"]["mix"].copy()
            if endpoint==0 and not all(exact(a,b) for a,b in zip(st.arrays(),old.arrays())):
                raise AssertionError("Trainable zero forward words")
            for h in (2e-6,1e-6):
                varied=dict(data);varied["mix"]=data["mix"]+h*d
                changed=scalar(initial(varied)[0],bar);fd=(changed-value)/h;tol=1e-5+2e-5*abs(analytic)
                rows.append({"h":h,"base":value,"changed":changed,"one_sided":fd,
                  "analytic":analytic,"error":abs(fd-analytic),"tolerance":tol})
                save_json(output/("FD_endpoint_"+str(int(endpoint))+"_"+str(len(rows))+".json"),rows[-1])
                if abs(fd-analytic)>tol:raise AssertionError("Endpoint derivative")
            records["endpoint_"+str(int(endpoint))]=rows
        def physical(data):
            st,it=initial(data);tr=q.rollout(data["body"],data["encoded"],16,state=st)
            calls["physical_rollout16"]+=1;return tr,it
        tr,it=physical(base)
        body,held,carry=q.pullback(tr,np.zeros((17,n,8),dtype="<f8"),terminal=bar)
        calls["physical_pullback"]+=1
        ib=f.pullback(it,carry);calls["initial_pullback"]+=1
        full=flatten(ib);full["body"]+=body;full["encoded"]+=held.sum(axis=0)
        directional("physical16_joint",base,directions,full,
                    lambda data:scalar(physical(data)[0].state(16),bar))
        bridge={k:rng.normal(0,.02,shape) for k,shape in inp.SHAPES.items()}
        augmented={k:v for k,v in base.items() if k!="encoded"};augmented.update(bridge)
        def chain(data):
            iw=inp.weights(*(data[k] for k in inp.SHAPES))
            x,xt=inp.forward(iw,data["embedding"],data["missing"]);calls["input_forward"]+=1
            mapped={k:data[k] for k in base if k!="encoded"};mapped["encoded"]=x
            tr,it=physical(mapped);return tr,it,xt
        tr,it,xt=chain(augmented)
        body,held,carry=q.pullback(tr,np.zeros((17,n,8),dtype="<f8"),terminal=bar)
        calls["physical_pullback"]+=1
        ib=f.pullback(it,carry);calls["initial_pullback"]+=1
        up=inp.pullback(xt,held.sum(axis=0)+ib["encoded"]);calls["input_pullback"]+=1
        chain_bars={"body":body+ib["body"],"adapter":ib["adapter"],
          "embedding":up["embedding"]+ib["embedding"],"missing":up["missing"]+ib["missing"],
          **ib["initial_weights"],**{k:up[k] for k in inp.SHAPES}}
        cd={k:directions[k] if k in directions else rng.normal(size=v.shape)/np.sqrt(v.size)
            for k,v in augmented.items()}
        directional("input_bridge_physical16_joint",augmented,cd,chain_bars,
                    lambda data:scalar(chain(data)[0].state(16),bar))
        # The projection gate and lambda1 local chart have separate proved roles.
        block=np.eye(48)/49-np.ones((48,48))/(49*49);eigen=np.linalg.eigvalsh(block)
        if abs(eigen[0]-1/2401)>2e-16 or np.max(np.abs(eigen[1:]-1/49))>2e-16:
            raise AssertionError("Constructive softmax minor")
        records["rank_construction"]={"boundary_diagonal":q.SPAN/4,"mass_minor_dimension":48,
          "mass_minor_min_eigenvalue":float(eigen[0]),"mass_minor_other_eigenvalue":1/49,
          "cells":8,"analytic_local_rank_at_declared_anchor_lambda1":392,
          "scope":"Rank392 is conditional on the projection gate, nonzero gain and lambda1; no intermediate-lambda or task-performance claim"}
        for label,group in (("input",base),("direction",directions),("local_gradient",gradient),
            ("physical_gradient",full),("bridge_input",bridge),("chain_gradient",chain_bars)):
            arrays.update({label+"_"+k:v for k,v in group.items()})
        arrays.update({"chain_direction_"+k:cd[k] for k in bridge})
        arrays.update({"cotangent_"+str(i):v for i,v in enumerate(bar.arrays())})
        for label,st in (("legacy",cold_state),("mixture",state),("chain_terminal",tr.state(16))):
            arrays.update({label+"_"+str(i):v for i,v in enumerate(st.arrays())})
        with (output/"NUMERICAL_WORDS.original.npz").open("xb") as out:
            np.savez_compressed(out,**arrays);out.flush();os.fsync(out.fileno())
        wordbytes=(output/"NUMERICAL_WORDS.original.npz").read_bytes()
        with np.load(output/"NUMERICAL_WORDS.original.npz",allow_pickle=False) as saved:
            if set(saved.files)!=set(arrays):raise ValueError("Saved array membership")
            for k,v in arrays.items():
                if not exact(saved[k],v):raise ValueError("Saved words "+k)
        result={"schema":"hepta.initial-law.walsh-numerical-qualification.v1","status":"PASSED",
          "source_manifest_sha256":source_manifest_sha256,"seed":20261226,"rows":n,
          "augmentation_parameters":f.PARAMETERS,"projection_add_sub_per_example":f.PROJECTION_ADDS_PER_EXAMPLE,
          "static_work":f.work(tape),
          "calls":calls,"checks":records,"wall_seconds":time.monotonic()-start,
          "words":{"file":"NUMERICAL_WORDS.original.npz","bytes":len(wordbytes),
            "sha256":hashlib.sha256(wordbytes).hexdigest(),"arrays":len(arrays)},
          "scope":{"mathematical_operator_qualification":True,"real_natural_data":False,
            "new_encoder_forwards":0,"new_bank_or_eval_reads":0,"training_updates":0,
            "native_C0_executed":False,"expanded21node_core_executed":False,
            "quality_advantage_claimed":False,"extra_tariff_calibrated":False}}
        save_json(output/"RESULT.json",result)
        print(json.dumps({"status":"PASSED","checks":len(records),"wall_seconds":result["wall_seconds"],
                         "words_bytes":len(wordbytes),"calls":calls},sort_keys=True),flush=True)
        return result
    except BaseException as error:
        if arrays:
            with (output/"PARTIAL_NUMERICAL_WORDS.original.npz").open("xb") as partial:
                np.savez_compressed(partial,**arrays);partial.flush();os.fsync(partial.fileno())
        save_json(output/"FAILURE.json",{"status":"FAILED","type":type(error).__name__,
          "message":str(error),"traceback":traceback.format_exc(),"completed_checks":records,
          "calls":calls,"wall_seconds":time.monotonic()-start})
        raise
