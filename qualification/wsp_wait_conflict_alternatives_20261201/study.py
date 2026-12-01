"""Exact KEEP-advantage diagnosis of50 source-bound WAIT conflict states; no forward."""
from fractions import Fraction as F
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from collections import Counter
import gzip,hashlib,json,os,sys,time,traceback,zipfile
import numpy as np

TAU=F(1,2**20)
NAMES={0:"STOP",1:"WAIT",2:"READ",3:"REPAIR",4:"SUBMIT0",5:"SUBMIT1"}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def write(path,x):
    with path.open("x") as f:
        json.dump(x,f,indent=2,allow_nan=False);f.write("\n");f.flush();os.fsync(f.fileno())


def main(root):
    start,wall=time.process_time(),time.monotonic();out=root/"result";out.mkdir(exist_ok=False)
    protocol=json.loads((root/"PROTOCOL.json").read_text())
    parent=root.parent;qr=parent/"q_stage_v1/result";qb=parent/"q_stage_v1/independent_q_v1"
    result=None;counts={"neural_forward_calls":0,"solver_calls":0,"worlds_read":0,
        "exact_recursive_policy_values":0,"exact_reverse_policy_values":0,"legal_advantages":0}
    def budget():
        if time.process_time()-start>120 or time.monotonic()-wall>600:raise TimeoutError("diagnostic bound")
    try:
        cert_raw=(qr/"FARKAS_CERTIFICATE.private.json").read_bytes()
        assert sha(cert_raw)==protocol["input"]["Q_certificate_sha256"]
        verified=(qb/"RESULT.json").read_bytes()
        assert sha(verified)==protocol["input"]["Q_independent_result_sha256"]
        verify=json.loads(verified);assert verify["status"]=="INDEPENDENT_FIXED_B_Q147_FARKAS_AND_FULL_POLICY_PASS"
        assert verify["support_rows"]==50 and verify["support_worlds"]==38
        cert=json.loads(cert_raw);contexts=json.loads((qr/"CONTEXTS.private.json").read_text())
        q_manifest=json.loads((qr/"MANIFEST.json").read_text())
        b_manifest=json.loads((parent/"result/MANIFEST.json").read_text())
        for name in ("CONTEXTS.private.json","FIXED_POLICY.private.npz","FARKAS_CERTIFICATE.private.json"):
            b=(qr/name).read_bytes();pin=q_manifest[name];assert sha(b)==pin["sha256"] and len(b)==pin["bytes"]
        fixed=np.load(qr/"FIXED_POLICY.private.npz",allow_pickle=False)
        source=json.loads((parent/"INPUT_PROVENANCE.private.json").read_text())
        archive_bytes=Path(source["archive_path"]).read_bytes()
        assert sha(archive_bytes)==protocol["input"]["old128_archive_sha256"]
        B_packed=(parent/"result/ALL_CORRECT_TERMINAL/PROPOSED_B49.MODEL.json.gz").read_bytes()
        assert sha(B_packed)==protocol["input"]["fixed_B_sha256"]
        witnesses=[];global_states=set()
        for item in cert["support"]:
            global_state,kind,selected,competitor=item["descriptor"]
            assert kind in (0,1)
            assert (kind==0 and selected==-1 and competitor==1) or (kind==1 and selected==1 and competitor==-1)
            context=next(c for c in contexts if c["start"]<=global_state<c["end"])
            assert global_state not in global_states;global_states.add(global_state)
            witnesses.append({"global_state":global_state,"ordinal":context["ordinal"],"state":global_state-context["start"],
                "source_constraint_row":item["row"],"source_constraint_kind":kind,"lambda_exact":item["lambda"]})
        records=[]
        with zipfile.ZipFile(BytesIO(archive_bytes)) as archive:
            obs=[json.loads(x) for x in archive.read("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            for ordinal in sorted({w["ordinal"] for w in witnesses}):
                budget()
                prefix=f"repair/confirmation/world_{ordinal:03}/"
                raw=gzip.decompress(archive.read(prefix+"graph.private.json.gz"))
                assert sha(raw)==obs[ordinal]["graph_sha256"];g=json.loads(raw)
                with np.load(BytesIO(archive.read(prefix+"arrays.private.npz")),allow_pickle=False) as ar:
                    actions=ar["KEEP_actions"].copy();scores=ar["KEEP_scores"].copy()
                mask=np.asarray(g["masks"],dtype=bool)
                assert np.array_equal(np.where(mask,scores,-np.inf).argmax(1),actions)
                @lru_cache(None)
                def value(i):
                    a=int(actions[i])
                    if a in (0,4,5):return F(g["terminal"][i][a])
                    total=F(0)
                    for p,j,fee in g["edges"][i][a-1]:
                        assert g["states"][j]["tick"]==g["states"][i]["tick"]+1
                        total+=F(p)*(value(j)-F(fee))
                    return total
                v=[value(i) for i in range(len(actions))]
                reverse=[F(0)]*len(actions)
                for i in sorted(range(len(actions)),key=lambda i:(-g["states"][i]["tick"],-i)):
                    a=int(actions[i])
                    reverse[i]=F(g["terminal"][i][a]) if a in (0,4,5) else sum(
                        (F(p)*(reverse[j]-F(fee)) for p,j,fee in g["edges"][i][a-1]),F(0))
                assert reverse==v
                occupancy=[F(0)]*len(actions);occupancy[g["initial"]]=F(1)
                for i in sorted(range(len(actions)),key=lambda i:(g["states"][i]["tick"],i)):
                    if actions[i] in (1,2,3):
                        for p,j,fee in g["edges"][i][int(actions[i])-1]:
                            occupancy[j]+=occupancy[i]*F(p)
                name=f"ALL_CORRECT_TERMINAL/world_{ordinal:03}.B_only.private.npz"
                braw=(parent/"result"/name).read_bytes();pin=b_manifest[name]
                assert sha(braw)==pin["sha256"] and len(braw)==pin["bytes"]
                with np.load(BytesIO(braw),allow_pickle=False) as ba:
                    terminal=np.column_stack((np.zeros(len(actions)),ba["terminal_scores"]))
                    winner=np.asarray([0,4,5])[np.where(mask[:,[0,4,5]],terminal,-np.inf).argmax(1)]
                    assert np.array_equal(winner,ba["winner"])
                context=contexts[ordinal]
                assert context["ordinal"]==ordinal
                for witness in [w for w in witnesses if w["ordinal"]==ordinal]:
                    i=witness["state"];global_state=witness["global_state"]
                    target=int(fixed["desired"][global_state]);old=int(actions[i]);win=int(winner[i])
                    assert target==(old if old in (1,2,3) else win)
                    assert fixed["terminal_scores"][global_state].tobytes()==terminal[i].tobytes()
                    action_rows=[]
                    for a in range(6):
                        if not mask[i,a]:
                            action_rows.append({"action":a,"name":NAMES[a],"legal":False});continue
                        q=F(g["terminal"][i][a]) if a in (0,4,5) else sum(
                            (F(p)*(v[j]-F(fee)) for p,j,fee in g["edges"][i][a-1]),F(0))
                        advantage=q-v[i]
                        possible=a in (1,2,3) or a==win
                        action_rows.append({"action":a,"name":NAMES[a],"legal":True,
                            "argmax_possible_at_this_state_ignoring_joint_norm":possible,
                            "advantage_exact":str(advantage),"advantage":float(advantage),
                            "nonnegative":advantage>=0,"reserve_at_least_2pow_minus20":advantage>=TAU,
                            "different_from_current_target":a!=target})
                        counts["legal_advantages"]+=1
                    assert F(action_rows[old]["advantage_exact"])==0
                    assert F(action_rows[target]["advantage_exact"])>=0
                    nonnegative=[r["action"] for r in action_rows if r.get("legal") and
                        r.get("argmax_possible_at_this_state_ignoring_joint_norm") and r["action"]!=target and r["nonnegative"]]
                    reserved=[r["action"] for r in action_rows if r.get("legal") and
                        r.get("argmax_possible_at_this_state_ignoring_joint_norm") and r["action"]!=target and r["reserve_at_least_2pow_minus20"]]
                    best=max((F(action_rows[a]["advantage_exact"]) for a in reserved),default=F(0))
                    records.append({**witness,"domain":obs[ordinal]["domain"],"old_action":old,"current_target":target,
                        "fixed_B_terminal_winner":win,"fixed_terminal_words_hex":[float(x).hex() for x in terminal[i]],
                        "baseline_value_exact":str(v[i]),"KEEP_root_occupancy_exact":str(occupancy[i]),
                        "KEEP_root_occupancy":float(occupancy[i]),"designated_world80_state0":ordinal==80 and i==0,
                        "all_legal_actions":action_rows,"nonnegative_alternatives":nonnegative,"reserve_alternatives":reserved,
                        "largest_reserved_advantage_exact":str(best),
                        "occupancy_times_largest_reserve_advantage_exact":str(occupancy[i]*best),
                        "STOP_argmax_blocked_by_fixed_terminal_confidence":bool(mask[i,0] and win!=0)})
                counts["worlds_read"]+=1;counts["exact_recursive_policy_values"]+=len(v);counts["exact_reverse_policy_values"]+=len(v)
            assert len(records)==50 and counts["worlds_read"]==38
        records.sort(key=lambda r:r["global_state"])
        write(out/"ALL50_ACTIONS.private.json",records)
        ranked=sorted((r for r in records if r["reserve_alternatives"]),key=lambda r:(-F(r["lambda_exact"]),r["global_state"]))
        summaries=[{"global_state":r["global_state"],"ordinal":r["ordinal"],"state":r["state"],
            "source_constraint_kind":r["source_constraint_kind"],"lambda":float(F(r["lambda_exact"])),
            "old_action":r["old_action"],"current_target":r["current_target"],"fixed_B_terminal_winner":r["fixed_B_terminal_winner"],
            "reserve_alternatives":r["reserve_alternatives"],"nonnegative_alternatives":r["nonnegative_alternatives"],
            "KEEP_root_occupancy":r["KEEP_root_occupancy"],
            "largest_reserved_advantage":float(F(r["largest_reserved_advantage_exact"])),
            "designated_world80_state0":r["designated_world80_state0"]} for r in ranked]
        write(out/"DIAGNOSTIC_PRIORITY.private.json",summaries)
        alternative_counts=Counter(a for r in records for a in r["reserve_alternatives"])
        result={"status":"EXACT_KEEP_ADVANTAGE_DIAGNOSTIC_COMPLETE","core_states":50,"core_worlds":38,
            "core_states_with_reserved_alternative":len(ranked),
            "core_states_with_nonnegative_alternative":sum(bool(r["nonnegative_alternatives"]) for r in records),
            "reserved_alternative_action_counts":{NAMES[k]:v for k,v in sorted(alternative_counts.items())},
            "all_core_STOP_argmax_blocked":all(r["STOP_argmax_blocked_by_fixed_terminal_confidence"] for r in records),
            "reserved_states_with_positive_KEEP_occupancy":sum(F(r["KEEP_root_occupancy_exact"])>0 for r in ranked),
            "designated_target_in_core":any(r["designated_world80_state0"] for r in records),
            "max_reserved_alternatives_per_state":max((len(r["reserve_alternatives"]) for r in records),default=0),
            "counts":counts,"fixed_B_sha256":protocol["input"]["fixed_B_sha256"],
            "certificate_sha256":protocol["input"]["Q_certificate_sha256"],
            "margin_scope":protocol["safe_threshold"],"no_candidate_or_branch_set_selected":True,
            "new_worlds":0,"new512_used":False,"cpu_seconds":time.process_time()-start,"wall_seconds":time.monotonic()-wall,
            "protocol_sha256":sha((root/"PROTOCOL.json").read_bytes())}
    except BaseException:
        result={"status":"FAILED_DIAGNOSTIC_PREFIX_PRESERVED","error":traceback.format_exc(),"counts":counts,
            "new_worlds":0,"new512_used":False,"no_candidate_or_branch_set_selected":True}
    finally:
        write(out/"RESULT.json",result)
        manifest={str(p.relative_to(out)):{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
            for p in sorted(out.rglob("*")) if p.is_file()}
        write(out/"MANIFEST.json",manifest);print(json.dumps(result),flush=True)


if __name__=="__main__":
    main(Path(sys.argv[1]))
