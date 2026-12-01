"""Frozen four-arm confidence-gauge control; stored actual words, no network forward."""
from fractions import Fraction as F
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import copy,gzip,hashlib,json,math,os,resource,struct,subprocess,sys,time,traceback,types,zipfile
import numpy as np

ARMS=["KEEP","B_ONLY","GAUGE_EXACT_COMPARISON","GAUGE_F64"]
TERMINAL=(0,4,5)


def sha(b):return hashlib.sha256(b).hexdigest()


def write(path,obj):
    with path.open("x") as f:
        json.dump(obj,f,indent=2,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())


def compressed_json(path,obj):
    raw=(json.dumps(obj,separators=(",",":"),allow_nan=False)+"\n").encode()
    with path.open("xb") as f:f.write(gzip.compress(raw,compresslevel=6,mtime=0));f.flush();os.fsync(f.fileno())


def bits(x):return struct.pack("<d",float(x))


def choose(row,mask):
    legal=[a for a in range(6) if mask[a]]
    assert legal
    return max(legal,key=lambda a:(row[a],-a))


def recursive_values(g,actions):
    @lru_cache(None)
    def value(i):
        a=int(actions[i])
        if a in TERMINAL:return F(g["terminal"][i][a])
        total=F(0)
        for p,j,fee in g["edges"][i][a-1]:
            assert p>=0 and g["states"][j]["tick"]==g["states"][i]["tick"]+1
            total+=F(p)*(value(j)-F(fee))
        return total
    return [value(i) for i in range(len(actions))]


def main(root):
    before,wall=time.process_time(),time.monotonic();parent=root.parent
    out=root/"result";out.mkdir(exist_ok=False)
    (out/"worlds").mkdir();(out/"expanded_programs").mkdir()
    proto=json.loads((root/"PROTOCOL.json").read_text());pin=proto["inputs"]
    counts=dict(new_body_matrix_forwards=0,new_head_matrix_forwards=0,new_training_steps=0,
        new_worlds=0,worlds=0,states=0,captured_KEEP_score_words=0,captured_new_B_terminal_words=0,
        exact_confidence_subtractions=0,exact_nonterminal_additions=0,
        f64_confidence_subtractions=0,f64_nonterminal_additions=0,
        independent_RN_checks=0,signed_zero_RN_word_differences=0,
        raw_reverse_DPs=0,raw_recursive_DPs=0,raw_value_equalities=0,native_calls=0,native_action_equalities=0)
    diagnostics=dict(old_pair_antisymmetry_failures=0,new_pair_antisymmetry_failures=0,
        old_confidence_zero=0,new_confidence_zero=0,old_selected_STOP=0,
        old_selected_terminal_new_confidence_zero=0,
        old_correct_terminal_states=0,new_direction_failures_on_old_correct_terminals=0,
        exact_nonterminal_action_changes=0,f64_nonterminal_action_changes=0,
        f64_vs_exact_action_changes=0,exact_vs_existing_desired_changes=0,
        nondegenerate_existing_desired_changes=0,
        exact_selected_terminal_negative_reward_changes=0,
        f64_selected_terminal_negative_reward_changes=0)
    raw_worlds=[];world_identities=[];normalized_rows=[];final=None
    def budget():
        if time.process_time()-before>300 or time.monotonic()-wall>1500:
            raise TimeoutError("frozen gauge CPU/wall budget")
    def checked(path,digest):
        b=path.read_bytes();assert sha(b)==digest;return b
    def pinned(folder,manifest,name):
        b=checked(folder/name,manifest[name]["sha256"]);assert len(b)==manifest[name]["bytes"];return b
    try:
        assert proto["arms"]==ARMS and np.__version__=="2.3.5"
        replay_path=Path(pin["normalized_replay_path"])
        replay_raw=checked(replay_path,pin["normalized_replay_sha256"])
        replay=types.ModuleType("frozen_normalized_replay")
        exec(compile(replay_raw,str(replay_path),"exec"),replay.__dict__)
        binary=Path(pin["normalized_binary_path"])
        checked(binary,pin["normalized_binary_sha256"])
        bd=parent/"result";qr=parent/"q_stage_v1/result"
        bm=json.loads(checked(bd/"MANIFEST.json",pin["B_manifest_sha256"]))
        qm=json.loads(checked(qr/"MANIFEST.json",pin["Q_manifest_sha256"]))
        checked(parent/"independent_b_v1/RESULT.json",pin["independent_B_result_sha256"])
        checked(parent/"q_stage_v1/independent_q_v1/RESULT.json",pin["independent_Q_result_sha256"])
        contexts=json.loads(pinned(qr,qm,"CONTEXTS.private.json"))
        ideal=json.loads(pinned(qr,qm,"IDEAL_POLICY_PER_WORLD.private.json"))
        with np.load(BytesIO(pinned(qr,qm,"FIXED_POLICY.private.npz")),allow_pickle=False) as z:
            fixed={k:z[k].copy() for k in z.files}
        source=json.loads((parent/"INPUT_PROVENANCE.private.json").read_text())
        archive_path=Path(source["archive_path"])
        assert archive_path.stat().st_size==pin["old128_archive_bytes"]
        with archive_path.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()==pin["old128_archive_sha256"]
        B_packed=checked(bd/"ALL_CORRECT_TERMINAL/PROPOSED_B49.MODEL.json.gz",pin["all_correct_B49_gzip_sha256"])
        Bmodel=json.loads(gzip.decompress(B_packed))
        with zipfile.ZipFile(archive_path) as archive:
            keep_packed=archive.read("repair/candidates/KEEP.MODEL.json.gz")
            assert sha(keep_packed)==pin["KEEP_gzip_sha256"]
            raw=gzip.decompress(keep_packed);assert sha(raw)==pin["KEEP_raw_sha256"]
            model=json.loads(raw)
            restored=copy.deepcopy(Bmodel)
            restored["network"]["w2"][3]=model["network"]["w2"][3]
            restored["network"]["b2"][3]=model["network"]["b2"][3]
            assert restored==model
            network_words=sum(np.asarray(model["network"][k]).size for k in ("w1","b1","w2","b2"))
            assert network_words==4324
            oldB=np.r_[model["network"]["w2"][3],model["network"]["b2"][3]]
            newB=np.r_[Bmodel["network"]["w2"][3],Bmodel["network"]["b2"][3]]
            assert oldB.shape==newB.shape==(49,)
            oldQ=np.c_[np.asarray(model["network"]["w2"])[:3],np.asarray(model["network"]["b2"])[:3]]
            newQ=np.c_[np.asarray(Bmodel["network"]["w2"])[:3],np.asarray(Bmodel["network"]["b2"])[:3]]
            assert oldQ.tobytes()==newQ.tobytes()
            Bdelta2=sum(((F(float(x))-F(float(y)))**2 for x,y in zip(newB,oldB)),F(0))
            for variant in ARMS[2:]:
                write(out/"expanded_programs"/(variant+".private.json"),{
                    "schema":"hepta.experimental-confidence-gauge-stored-score-control.v1",
                    "base_checkpoint_gzip_sha256":pin["KEEP_gzip_sha256"],
                    "new_B_source_checkpoint_gzip_sha256":pin["all_correct_B49_gzip_sha256"],
                    "additional_B49_words_hex":[float(x).hex() for x in newB],
                    "base_network_words":4324,"conceptual_network_words":4373,"conceptual_head_count":5,
                    "old_B_reference":"The unchanged B49 in the base checkpoint.",
                    "variant":variant,"arithmetic":proto["formula"]["exact" if variant==ARMS[2] else "f64"],
                    "existing_native_four_head_profile_compatible":False,
                    "executable_scope":"This source combines stored source-bound head outputs; no native extended model forward is claimed."})
            observations=[json.loads(x) for x in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            assert len(observations)==len(contexts)==len(ideal)==128
            tables=model["core"]["tables"];selectors={(t["dt"],t["drive"]) for t in tables}
            with (out/"NORMALIZED_INPUT.bin").open("xb") as native_input:
                native_input.write(b"HNDPv001"+replay.uints(len(tables)))
                for table in tables:
                    assert len(table["matrix"])==33 and all(len(row)==33 for row in table["matrix"])
                    for row in table["matrix"]:native_input.write(replay.words(row))
                assert np.asarray(model["confusion"]).shape==(2,2)
                for row in model["confusion"]:native_input.write(replay.words(row))
                native_input.write(replay.uints(128,len(ARMS)))
                for ordinal in range(128):
                    budget();prefix=f"repair/confirmation/world_{ordinal:03}/"
                    graph_raw=gzip.decompress(archive.read(prefix+"graph.private.json.gz"))
                    assert sha(graph_raw)==observations[ordinal]["graph_sha256"];g=json.loads(graph_raw)
                    arrays_raw=archive.read(prefix+"arrays.private.npz")
                    with np.load(BytesIO(arrays_raw),allow_pickle=False) as arr:
                        oldS,oldA=arr["KEEP_scores"].copy(),arr["KEEP_actions"].copy()
                    mask=np.asarray(g["masks"],dtype=bool);n=len(g["states"])
                    assert oldS.shape==mask.shape==(n,6) and np.isfinite(oldS).all()
                    assert mask[:,[0,4,5]].all()
                    assert np.array_equal(np.asarray([choose(row,m) for row,m in zip(oldS,mask)]),oldA)
                    context=contexts[ordinal];assert context["ordinal"]==ordinal
                    span=slice(context["start"],context["end"]);assert context["end"]-context["start"]==n
                    assert np.array_equal(oldA,fixed["original_actions"][span])
                    braw=pinned(bd,bm,f"ALL_CORRECT_TERMINAL/world_{ordinal:03}.B_only.private.npz")
                    with np.load(BytesIO(braw),allow_pickle=False) as arr:newT=arr["terminal_scores"].copy()
                    assert newT.shape==(n,2) and np.isfinite(newT).all()
                    assert np.column_stack((np.zeros(n),newT)).tobytes()==fixed["terminal_scores"][span].tobytes()
                    Bscores=oldS.copy();Bscores[:,4:]=newT
                    Fscores=oldS.copy();Fscores[:,4:]=newT
                    exact_actions=[];f64_actions=[];b_actions=[]
                    cold=np.maximum(oldS[:,4],oldS[:,5]);cnew=np.maximum(newT[:,0],newT[:,1])
                    assert (cold>=0).all() and (cnew>=0).all()
                    delta_words=np.empty(n)
                    differences=[];proof_rows=[]
                    for i in range(n):
                        co,cn=float(cold[i]),float(cnew[i])
                        old_pair=[F(float(x)) for x in oldS[i,4:]]
                        new_pair=[F(float(x)) for x in newT[i]]
                        antisym_old=old_pair[0]==-old_pair[1];antisym_new=new_pair[0]==-new_pair[1]
                        diagnostics["old_pair_antisymmetry_failures"]+=not antisym_old
                        diagnostics["new_pair_antisymmetry_failures"]+=not antisym_new
                        assert antisym_old and antisym_new
                        d=F(cn)-F(co);df=cn-co;delta_words[i]=df
                        assert math.isfinite(df)
                        rn=float(d);assert df==rn
                        if df==0 and bits(df)!=bits(rn):counts["signed_zero_RN_word_differences"]+=1
                        elif df!=0:assert bits(df)==bits(rn)
                        exact=[F(float(x))+d for x in oldS[i,:4]]+new_pair
                        for a in range(4):
                            Fscores[i,a]=float(oldS[i,a])+df
                            expected=float(F(float(oldS[i,a]))+F(df))
                            assert float(Fscores[i,a])==expected and math.isfinite(expected)
                            if expected==0 and bits(Fscores[i,a])!=bits(expected):
                                counts["signed_zero_RN_word_differences"]+=1
                            elif expected!=0:assert bits(Fscores[i,a])==bits(expected)
                        ea=choose(exact,mask[i]);fa=choose(Fscores[i],mask[i]);ba=choose(Bscores[i],mask[i])
                        exact_actions.append(ea);f64_actions.append(fa);b_actions.append(ba)
                        old=int(oldA[i]);oldtw=4 if old_pair[0]>=old_pair[1] else 5
                        newtw=4 if new_pair[0]>=new_pair[1] else 5
                        old_correct=F(g["terminal"][i][oldtw])>=F(g["terminal"][i][9-oldtw])
                        direction_safe=F(g["terminal"][i][newtw])>=F(g["terminal"][i][oldtw])
                        diagnostics["old_correct_terminal_states"]+=old_correct
                        diagnostics["new_direction_failures_on_old_correct_terminals"]+=old_correct and not direction_safe
                        diagnostics["old_confidence_zero"]+=co==0
                        diagnostics["new_confidence_zero"]+=cn==0
                        diagnostics["old_selected_STOP"]+=old==0
                        diagnostics["old_selected_terminal_new_confidence_zero"]+=(old in (4,5) and cn==0)
                        diagnostics["exact_nonterminal_action_changes"]+=(old in (0,1,2,3) and ea!=old)
                        diagnostics["f64_nonterminal_action_changes"]+=(old in (0,1,2,3) and fa!=old)
                        diagnostics["f64_vs_exact_action_changes"]+=fa!=ea
                        wanted=int(fixed["desired"][context["start"]+i])
                        diagnostics["exact_vs_existing_desired_changes"]+=ea!=wanted
                        degenerate=old==0 or (old in (4,5) and cn==0)
                        diagnostics["nondegenerate_existing_desired_changes"]+=not degenerate and ea!=wanted
                        if old in (4,5) and ea in (4,5):
                            diagnostics["exact_selected_terminal_negative_reward_changes"]+=F(g["terminal"][i][ea])<F(g["terminal"][i][old])
                        if old in (4,5) and fa in (4,5):
                            diagnostics["f64_selected_terminal_negative_reward_changes"]+=F(g["terminal"][i][fa])<F(g["terminal"][i][old])
                        if fa!=ea or ea!=wanted or (old_correct and not direction_safe):
                            differences.append({"state":i,"old_action":old,"exact_action":ea,"f64_action":fa,
                                "existing_desired":wanted,"degenerate":degenerate,"old_correct_terminal":old_correct,
                                "old_scores_hex":[float(x).hex() for x in oldS[i]],
                                "new_terminal_words_hex":[float(x).hex() for x in newT[i]],
                                "exact_delta":str(d),"f64_delta_hex":df.hex(),
                                "exact_scores":[str(x) for x in exact],"f64_scores_hex":[float(x).hex() for x in Fscores[i]]})
                        if cn==0 or co==0:
                            proof_rows.append({"state":i,"Cold_hex":co.hex(),"Cnew_hex":cn.hex(),"old_action":old,
                                "exact_action":ea,"f64_action":fa,"new_terminal_winner":newtw,
                                "old_terminal_correct":old_correct,"direction_safe":direction_safe})
                    actions={"KEEP":np.asarray(oldA,dtype=np.int64),"B_ONLY":np.asarray(b_actions,dtype=np.int64),
                        "GAUGE_EXACT_COMPARISON":np.asarray(exact_actions,dtype=np.int64),
                        "GAUGE_F64":np.asarray(f64_actions,dtype=np.int64)}
                    for a in ARMS:assert all(mask[i,x] for i,x in enumerate(actions[a]))
                    onehot=np.eye(6,dtype=np.float64)[actions["GAUGE_EXACT_COMPARISON"]]
                    scores={"KEEP":oldS,"B_ONLY":Bscores,"GAUGE_EXACT_COMPARISON":onehot,"GAUGE_F64":Fscores}
                    native_scores={a:replay.clean_scores(scores[a].tolist(),g["masks"]) for a in ARMS}
                    assert all((dt,drive) in selectors for dt,drive in zip(g["public"]["duration"],g["public"]["drive"]))
                    assert g["public"]["deadline"]==g["public"]["target_tick"]==6
                    assert all(.5<=r<=1 for r in g["public"]["reliability"])
                    native_input.write(replay.pack_world(g,native_scores,arms=ARMS))
                    vals={};metrics={}
                    for arm in ARMS:
                        v=replay.raw_value(g,actions[arm].tolist());v2=recursive_values(g,actions[arm])
                        assert v==v2;vals[arm]=v
                        counts["raw_reverse_DPs"]+=1;counts["raw_recursive_DPs"]+=1;counts["raw_value_equalities"]+=n
                    base=vals["KEEP"]
                    for arm in ARMS:
                        delta=[v-b for v,b in zip(vals[arm],base)]
                        diff=actions[arm]!=actions["KEEP"]
                        previous_nonterm=np.isin(actions["KEEP"],[0,1,2,3])
                        root_delta=delta[g["initial"]]
                        metrics[arm]={"root_gain_exact":str(root_delta),"root_gain":float(root_delta),
                            "all_state_NI":all(x>=0 for x in delta),
                            "negative_states":sum(x<0 for x in delta),"positive_states":sum(x>0 for x in delta),
                            "worst_state_gain_exact":str(min(delta)),"changed_actions":int(np.sum(diff)),
                            "old_nonterminal_changed":int(np.sum(diff&previous_nonterm)),
                            "terminal_direction_changes":sum(int(int(actions["KEEP"][i]) in (4,5) and int(actions[arm][i]) in (4,5)
                                and bool(actions["KEEP"][i]!=actions[arm][i])) for i in range(n))}
                    if np.array_equal(actions["GAUGE_EXACT_COMPARISON"],fixed["desired"][span]):
                        assert metrics["GAUGE_EXACT_COMPARISON"]["root_gain_exact"]==ideal[ordinal]["root_gain_exact"]
                    world_dir=out/"worlds"/f"world_{ordinal:03}";world_dir.mkdir()
                    np.savez_compressed(world_dir/"COMPOSITION.private.npz",
                        KEEP_scores=oldS,B_ONLY_scores=Bscores,GAUGE_F64_scores=Fscores,
                        Cold=cold,Cnew=cnew,delta_f64=delta_words,
                        **{a+"_actions":actions[a] for a in ARMS})
                    compressed_json(world_dir/"RAW_VALUES.private.json.gz",{a:[str(v) for v in vals[a]] for a in ARMS})
                    write(world_dir/"COMPARISON.private.json",{"world":ordinal,"domain":context["domain"],"states":n,
                        "metrics":metrics,"arithmetic_or_control_differences":differences,"degenerate_confidence_cases":proof_rows})
                    raw_worlds.append({"world":ordinal,"domain":context["domain"],"states":n,"metrics":metrics})
                    world_identities.append({"ordinal":ordinal,"graph_sha256":sha(graph_raw),"arrays_sha256":sha(arrays_raw),
                        "B_terminal_source_sha256":sha(braw),"state_order_sha256":g["state_order_sha256"],"states":n,
                        "composed_scores_sha256":{a:sha(scores[a].tobytes()) for a in ARMS},
                        "action_words_sha256":{a:sha(actions[a].tobytes()) for a in ARMS}})
                    counts["worlds"]+=1;counts["states"]+=n;counts["captured_KEEP_score_words"]+=oldS.size
                    counts["captured_new_B_terminal_words"]+=newT.size
                    counts["exact_confidence_subtractions"]+=n;counts["exact_nonterminal_additions"]+=4*n
                    counts["f64_confidence_subtractions"]+=n;counts["f64_nonterminal_additions"]+=4*n
                    counts["independent_RN_checks"]+=5*n
                native_input.flush();os.fsync(native_input.fileno())
            assert counts["worlds"]==128 and counts["states"]==59256
            write(out/"RAW_RESULTS.private.json",raw_worlds)
            write(out/"INPUT_LINEAGE.private.json",{
                "source_protocol_sha256":sha((root/"PROTOCOL.json").read_bytes()),
                "KEEP_gzip_sha256":pin["KEEP_gzip_sha256"],"B_gzip_sha256":pin["all_correct_B49_gzip_sha256"],
                "B49_delta_squared_exact":str(Bdelta2),"B49_delta_norm":math.sqrt(float(Bdelta2)),
                "B49_changed_words":sum(bits(a)!=bits(b) for a,b in zip(oldB,newB)),
                "original_network_words":4324,"conceptual_expanded_network_words":4373,
                "model_metadata_parameter_count_reported_by_prior_work":4332,
                "worlds":world_identities,"new_forward_calls":0,
                "NORMALIZED_INPUT_sha256":sha((out/"NORMALIZED_INPUT.bin").read_bytes()),
                "normalized_binary_sha256":pin["normalized_binary_sha256"],
                "normalized_replay_sha256":pin["normalized_replay_sha256"]})
            write(out/"PRE_NATIVE_RECEIPT.json",{"counts":counts.copy(),"diagnostics":diagnostics.copy(),
                "python_cpu_seconds":time.process_time()-before,"wall_seconds":time.monotonic()-wall})
            budget()
            command=[str(binary),str((out/"NORMALIZED_INPUT.bin").resolve()),str((out/"NORMALIZED_OUTPUT.bin").resolve())]
            write(out/"NATIVE_INTENT.json",{"command":command,"binary_sha256":pin["normalized_binary_sha256"],
                "input_sha256":sha((out/"NORMALIZED_INPUT.bin").read_bytes()),"invocations_authorized":1,
                "timeout_seconds":proto["resources"]["native_timeout_seconds"],"no_automatic_retry":True})
            c0=resource.getrusage(resource.RUSAGE_CHILDREN);t0=time.monotonic();counts["native_calls"]+=1
            try:
                run=subprocess.run(command,capture_output=True,timeout=proto["resources"]["native_timeout_seconds"])
            except subprocess.TimeoutExpired as exc:
                (out/"NATIVE.stdout").write_bytes(exc.stdout or b"")
                (out/"NATIVE.stderr").write_bytes(exc.stderr or b"")
                write(out/"NATIVE_RECEIPT.json",{"returncode":None,"timed_out":True,
                    "wall_seconds":time.monotonic()-t0,"no_automatic_retry":True})
                raise
            c1=resource.getrusage(resource.RUSAGE_CHILDREN)
            (out/"NATIVE.stdout").write_bytes(run.stdout);(out/"NATIVE.stderr").write_bytes(run.stderr)
            native_receipt={"returncode":run.returncode,"wall_seconds":time.monotonic()-t0,
                "cpu_seconds":c1.ru_utime+c1.ru_stime-c0.ru_utime-c0.ru_stime,
                "binary_sha256":pin["normalized_binary_sha256"],
                "input_sha256":sha((out/"NORMALIZED_INPUT.bin").read_bytes()),
                "output_sha256":sha((out/"NORMALIZED_OUTPUT.bin").read_bytes()) if (out/"NORMALIZED_OUTPUT.bin").exists() else None}
            write(out/"NATIVE_RECEIPT.json",native_receipt);assert run.returncode==0,run.stderr
            with (out/"NORMALIZED_OUTPUT.bin").open("rb") as stream:
                reader=replay.Reader(stream)
                assert reader.take(8)==b"HNDOv001" and reader.word()==128 and reader.word()==len(ARMS)
                extrema=[reader.number() for _ in range(4)]
                for ordinal in range(128):
                    budget();g=json.loads(gzip.decompress(archive.read(f"repair/confirmation/world_{ordinal:03}/graph.private.json.gz")))
                    n,initial=reader.word(),reader.word();assert n==len(g["states"]) and initial==g["initial"]
                    for i in range(n):
                        lo,hi=reader.band();assert 0<=lo<=hi<=1
                        for edges in g["edges"][i]:
                            assert reader.word()==len(edges)
                            for _ in edges:
                                lo,hi=reader.band();assert 0<=lo<=hi<=1
                    baseline=[reader.band() for _ in range(n)]
                    with np.load(out/"worlds"/f"world_{ordinal:03}"/"COMPOSITION.private.npz",allow_pickle=False) as arr:
                        for arm in ARMS:
                            expected=arr[arm+"_actions"];native=[]
                            for i in range(n):
                                a=reader.take(1)[0];assert a==int(expected[i])
                                native.append([reader.band() for _ in range(5)])
                                counts["native_action_equalities"]+=1
                            if arm=="KEEP":assert all(row[4]==(0.,0.) for row in native)
                            lo,hi=native[initial][4]
                            normalized_rows.append({"world":ordinal,"domain":contexts[ordinal]["domain"],"arm":arm,"states":n,
                                "root_gain_lower":lo,"root_gain_upper":hi,
                                "all_state_NI_certified":all(row[4][0]>=0 for row in native),
                                "certified_negative_states":sum(row[4][1]<0 for row in native),
                                "unresolved_states":sum(row[4][0]<0<=row[4][1] for row in native),
                                "min_state_gain_lower":min(row[4][0] for row in native),
                                "negative_one_step_compensated_states":sum(row[1][1]<0 and row[4][0]>=0 for row in native)})
                assert stream.read(1)==b""
        write(out/"NORMALIZED_RESULTS.private.json",normalized_rows)
        groups=[]
        for domain in ("IID","OOD"):
            raw_group=[r for r in raw_worlds if r["domain"]==domain];assert len(raw_group)==64
            for arm in ARMS:
                entries=[r["metrics"][arm] for r in raw_group]
                ns=[r for r in normalized_rows if r["domain"]==domain and r["arm"]==arm];assert len(ns)==64
                gains=[F(r["root_gain_exact"]) for r in entries];mean=sum(gains,F(0))/64
                lower=sum((F(r["root_gain_lower"]) for r in ns),F(0))/64
                upper=sum((F(r["root_gain_upper"]) for r in ns),F(0))/64
                groups.append({"domain":domain,"arm":arm,"worlds":64,"mean_raw_gain_exact":str(mean),"mean_raw_gain":float(mean),
                    "raw_root_wins":sum(g>0 for g in gains),"raw_root_ties":sum(g==0 for g in gains),"raw_root_losses":sum(g<0 for g in gains),
                    "raw_all_state_NI_worlds":sum(e["all_state_NI"] for e in entries),
                    "raw_negative_states":sum(e["negative_states"] for e in entries),
                    "raw_positive_states":sum(e["positive_states"] for e in entries),
                    "changed_actions":sum(e["changed_actions"] for e in entries),
                    "old_nonterminal_changes":sum(e["old_nonterminal_changed"] for e in entries),
                    "terminal_direction_changes":sum(e["terminal_direction_changes"] for e in entries),
                    "normalized_mean_gain_lower":replay.outward(lower,False),"normalized_mean_gain_upper":replay.outward(upper,True),
                    "normalized_all_state_NI_worlds":sum(e["all_state_NI_certified"] for e in ns),
                    "normalized_negative_states":sum(e["certified_negative_states"] for e in ns),
                    "normalized_unresolved_states":sum(e["unresolved_states"] for e in ns)})
        gate={}
        for arm in ARMS[2:]:
            gs=[g for g in groups if g["arm"]==arm]
            timing=diagnostics["exact_nonterminal_action_changes" if arm==ARMS[2] else "f64_nonterminal_action_changes"]==0
            gate[arm]={"finite_corpus_timing_retention":timing,
                "raw_all128_full_state_NI":all(g["raw_all_state_NI_worlds"]==64 for g in gs),
                "normalized_all128_full_state_NI_certified":all(g["normalized_all_state_NI_worlds"]==64 for g in gs),
                "some_positive_raw_development_root":any(g["raw_root_wins"]>0 for g in gs)}
        final={"schema":"hepta-confidence-gauge-old128-ablation-result-v1","status":"COMPLETE_FROZEN_FOUR_ARM_GAUGE_ABLATION",
            "arms":ARMS,"groups":groups,"gates":gate,"counts":counts,"diagnostics":diagnostics,
            "law_row_extrema":dict(zip(["T_min_lower","T_max_upper","C_min_lower","C_max_upper"],extrema)),
            "source_commit_bound_by_SOURCE_SEAL":True,
            "protocol_sha256":sha((root/"PROTOCOL.json").read_bytes()),
            "B49_delta_norm_identity_only":math.sqrt(float(Bdelta2)),
            "base_network_words":4324,"conceptual_extended_network_words":4373,"conceptual_heads":5,
            "existing_native_four_head_compatible":False,"new512_used":False,"fresh_quality_confirmation":False,
            "pure_fixed_architecture_weight_edit_success":False,"production_adoption":False,
            "online_extra_head_cost_not_benchmarked":True,
            "python_cpu_seconds":time.process_time()-before,"native_cpu_seconds":native_receipt["cpu_seconds"],
            "wall_seconds":time.monotonic()-wall}
    except BaseException:
        final={"status":"GAUGE_PREFIX_FAILED_OR_INCOMPLETE","error":traceback.format_exc(),"counts":counts,
            "diagnostics":diagnostics,"new512_used":False,"production_adoption":False}
    finally:
        write(out/"RESULT.json",final)
        manifest={str(p.relative_to(out)):{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
            for p in sorted(out.rglob("*")) if p.is_file()}
        write(out/"MANIFEST.json",manifest)
        print(json.dumps(final),flush=True)


if __name__=="__main__":
    main(Path(sys.argv[1]))
