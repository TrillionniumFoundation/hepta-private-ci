"""Offline receipt verification only. No model import, session execution or data delivery."""
from pathlib import Path
import argparse, hashlib, io, json, math, sys, zipfile

HERE=Path(__file__).resolve().parent
REC="c84e75a823bd1f68c04e40b38a6d728624e394084f7218a4eca65bbe615f4658"
BASE="c66770794b9e197677d8e43bf996466c7853e254d4507988b661f2087361b55c"
PLAN="a013ec026b1dfcaf7774c9c6751b058046ee489b376e4f618689a20f66e0cec9"
CODE="2182140cc7345f7901e5e6541736449bcb6163ce"
A="1ffc1ae837f5de8e94928f2c8ae818a0c2b9117033019ab78bf49917311a167e"
B="e7e1881c3c22a2b11c0bf38852cc73950398335a85ac1e06a26419595b7faaf7"
SUFFIX="abfecc914ac4968180aecebe9bc2fe7fc22b51f4a508a4e4b446dc2d5e731b15"
TRANSFER="d096d0ebed4a021e4419afdfffee81dcc8ccc5f63de5578fa370443c484b1473"
COMPARE="82322cf80b9ee55f4e47b71b01bc90440a1ef9ca59d557ff7ca292673f207969"
FILES={"ADOPTED.json":139,"transition.json":5988,"head_edit.json":1574,"head_edit.npz":33806,"state.npz":198478}

def enc(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def sha(b):
    return hashlib.sha256(b).hexdigest()

def need(ok,msg):
    if not ok:
        raise ValueError(msg)

def pin(path,expected):
    b=path.read_bytes()
    need(sha(b)==expected,"record hash mismatch")
    return b

def project():
    t=json.loads(pin(HERE/"receipt.json",REC))
    need(t["pinned_source_sha1"]==CODE and t["transfer_sha256"]==TRANSFER and
         t["comparison_sha256"]==COMPARE and t["effective_jobs"]==1 and t["authority_domains_added"]==0,"origin")
    p,d,r=t["preflight"],t["delivery"],t["result"]
    need(p["empty"] and not p["model"] and not p["distribution"],"original preflight")
    scripts=("caller.py","receive.py","supply.py","checks.py")
    need(set(p["hashes"])==set(scripts)|{"v2_plan.json"} and p["hashes"]["v2_plan.json"]==PLAN,"code set")
    for name in scripts:
        compile(pin(HERE/name,p["hashes"][name]),name,"exec")
    w=r["worker"]
    last=0
    identities=set()
    for name in ("prepare71","supply71","native71"):
        o=t["receipts"][name]
        need(last<o["created_unix_ms"]<=o["at_unix_ms"],"order")
        last=o["at_unix_ms"]
        need(o["launched"] and not (o["reused"] or o["timed_out"] or o["cancelled"] or o["automatic_retry"]) and
             o["exit_code"]==0 and o["stderr_bytes"]==0 and o["output_complete"] and o["output_durable"]
             and o["terminal_publication_confirmed"] and o["audit_recorded"],"complete job")
        identities.add(o["private_receipt_sha256"])
    need(len(identities)==3 and t["delivery_succeeded"] and t["receiver_succeeded"],"distinct receipts")
    # Restore only the original stdout tags dropped by the numeric projection.
    hashes={k:p["hashes"][k] for k in scripts+("v2_plan.json",)}
    prepare=dict(hashes=hashes,source_pinset=p["source_pinset"],reconstructed=p["reconstructed"],
                 empty=True,model=False,distribution=False)
    frames={"prepare71":json.dumps(prepare).encode(),"supply71":enc(dict(d,status="copied")),
            "native71":enc(dict(r,status="passed",commit=CODE,worker=dict(w,status="resumed")))}
    for name,body in frames.items():
        raw=body+b"\n"
        need(len(raw)==t["receipts"][name]["stdout_bytes"] and sha(raw)==t["receipts"][name]["stdout_sha256"],
             "process stdout "+name)
    need(d["file_sizes"]==FILES and d["files"]==5 and d["bytes"]==sum(FILES.values())==239985 and
         not (d["caller_report_in_packet"] or d["output_reference_in_packet"] or d["permission_created"] or d["ran_model"])
         and d["same_device_experiment"] and d["separate_inodes"] and d["original_unchanged"],"delivery")
    need(r["manifest_sha256"]==BASE and r["child_exit"]==0 and r["child_stderr_bytes"]==110 and
         r["source_files"]==20 and r["answer_opened_after_child_exit"] and r["verified_start_state"] and
         r["all_expected_fields_from_original_report"] and r["separate_caller_and_receiver"] and
         not (r["owner_credentials_created"] or r["production_activation"] or r["external_recipient"]
              or r["new_adoption"] or r["new_evaluation_tasks"] or r["qualifier_rerun"]),"trial scope")
    need(p["reconstructed"]==d["base_observation_sha256"]==w["base_observation_sha256"] and
         w["packet_sha256"]==d["packet_sha256"] and w["source_pinset_sha256"]==p["source_pinset"]
         and w["one_rebuilt_checkpoint"] and w["inputs_unchanged"],"shared observations")
    need(w["distinct_process_from_caller"] and w["cpu"] and w["all_bytes_verified"] and w["parameter_tensors"]==208 and
         w["assigned_scalars"]==100824092 and w["forward_events_before"]==0 and w["generation"]==8 and
         w["cursor"]==[3,7] and w["control_bytes"]==1024 and w["event_bytes"]==4*32*4,"resume boundary")
    m=w["work"]
    need(m["checkpoint_load_attempts"]==m["patch_validation_attempts"]==1 and m["forward_event_attempts"]==4
         and m["head_clone_scalars"]==7*4*1025 and m["model_fingerprint_passes"]==5
         and m["model_fingerprint_bytes"]==5*100824092*4 and m.get("snapshot_write_attempts",0)==0,"actual work")
    need(0<w["time_to_inspect_s"]<=w["time_through_advance_s"]<=r["wall_seconds"],"timing")
    need(w["returned_sha256"]==r["reference_npz_sha256"]==SUFFIX and w["returned_bytes"]==215934
         and w["arrays"]==r["matched_arrays"]==len(r["matched_array_sha256"])==10 and r["returned_npz_exact"],"returned arrays")
    need(w["session_identity_sha256"]=="3a1aac2c08beaa18d290f328cf2e54ab6ca952a1104bea0130216e9423600b32","edited identity")
    return t

def earlier(t,transfer,compare):
    a=json.loads(pin(transfer,TRANSFER))
    b=json.loads(pin(compare,COMPARE))
    need(a["manifest"]==BASE and a["local_only"] and a["independent_domains"]==b["independent_domains"]==0
         and not a["model_executed"] and not b["approved"] and b["transfer"]==TRANSFER,"earlier local scope")
    need(a["bytes"]==sum(a["lengths"])==403322992 and len(a["lengths"])==208 and
         sum(a["counts"])==416 and sum(a["sizes"])==2*a["bytes"],"stored redundancy")
    need(sorted(v["omitted"] for v in a["trials"])==[0,1,2],"three coverage runs")
    for v in a["trials"]:
        n=v["omitted"]
        need(v["repair_sha256"]==a["digests"][n] and v["sha256_verified_files"]==v["sha256_verified_payloads"]==208
             and len(v["assignment"])==208 and n not in v["assignment"],"reconstruction evidence")
        need(sorted(r["role"] for r in v["providers"])==sorted({0,1,2}-{n}) and
             sum(r["bytes"] for r in v["providers"])==a["bytes"] and sum(r["items"] for r in v["providers"])==208
             and all(r["reader_exit"]==0 for r in v["providers"]),"reader totals")
    orig,rebuilt=b["original"],b["reassembled"]
    need(orig["exec"]==A and rebuilt["exec"]==B and orig["parts"]==rebuilt["parts"] and
         len(b["equal"])==6 and set(b["equal"])==set(orig["parts"]) and all(b["equal"].values()),"paired earlier replay")
    for sample in (orig,rebuilt):
        reports=sample["reports"]
        need([reports[name]["passed"] for name in ("baseline","adopt","resume")]==[2,37,17] and
             reports["baseline"]["checkpoint"]==BASE,"earlier stage counts")
    need(t["result"]["owner_local_report_sha256"]==orig["reports"]["adopt"]["sha256"] and
         orig["reports"]["adopt"]["sha256"]!=rebuilt["reports"]["adopt"]["sha256"] and
         orig["parts"]["baseline/BASELINE.npz"]==t["result"]["trace_sha256"] and
         orig["parts"]["adopt/SUFFIX.npz"]==orig["parts"]["resume/SUFFIX.npz"]==SUFFIX and len(b["source"])==20,
         "original caller and same bytes")
    return b

def onsite(t):
    # No import of torch, numpy, or project model sources. Check the recorded files, not the model function.
    sys.path.insert(0,str(HERE))
    import checks as c
    import caller
    need(HERE==c.HOME and HERE.name=="hepta-hcsn-ce49-receive-2182140c-71","site root")
    origin=c.REBUILT.parent.parent
    b=earlier(t,origin/"first/transfer.json",origin/"replay/compare.json")
    plan=json.loads(pin(HERE/"v2_plan.json",PLAN))
    r=t["result"]
    w=r["worker"]
    need({k:v["sha256"] for k,v in plan["sources"].items()}==b["source"] and
         c.source_pins()==w["source_pinset_sha256"] and c.base_observation()==w["base_observation_sha256"],
         "same frozen source and physical inventory")
    need(c.storage_observation()==w["packet_sha256"],"same packet")
    values,events,prefix=caller.trusted()
    need(sha(values)==w["control_sha256"] and sha(events)==w["event_sha256"] and prefix==w["live_state_sha256"],
         "caller originals")
    goal=pin(caller.ORIGIN/"adopt/SUFFIX.npz",SUFFIX)
    need(caller.same_arrays(goal,pin(caller.ORIGIN/"resume/SUFFIX.npz",SUFFIX))==r["matched_array_sha256"],
         "raw reference array hashes")
    package=pin(c.CODE/"evidence_v2_2182140c.zip","a8ec3bace296aa295f6224a7ecc475c86e040947c40f4e14da981f15833925a7")
    expected=json.loads(values)
    with zipfile.ZipFile(io.BytesIO(package)) as z:
        root="results_0p1b_v2/"
        need(sha(z.read(root+"adopt/REPORT.json"))==r["owner_local_report_sha256"] and
             sha(z.read(root+"baseline/BASELINE.npz"))==r["trace_sha256"] and
             z.read(root+"adopt/SUFFIX.npz")==goal and sha(z.read(root+"EXECUTION.json"))==A,"pinned original")
        members={}
        for k,n in FILES.items():
            f=c.INBOX/k
            source=caller.ORIGIN/"adopt/race_1"/k
            members[k]=c.read(f,exact=n)
            need(not f.samefile(source) and members[k]==c.read(source,exact=n)==z.read(root+"adopt/race_1/"+k),
                 "physically separate byte copies")
        need(sha(members["ADOPTED.json"])==expected["expected_marker_sha256"] and
             json.loads(members["ADOPTED.json"])["transition_sha256"]==sha(members["transition.json"]),"marker chain")
        tr=json.loads(members["transition.json"])
        need(tr["after_binding"]==expected["expected_binding"] and tr["next_event_index"]==expected["expected_next_event_index"]
             and sha(enc(tr["after_identity"]))==w["session_identity_sha256"] and tr["state_sha256"]==sha(members["state.npz"]),
             "cross-directory session")
        need(tr["after_binding"]["head_edit"]=={"manifest_sha256":sha(members["head_edit.json"]),
               "arrays_sha256":sha(members["head_edit.npz"])},"edit identity")
    inventory=json.loads(pin(c.REBUILT/"manifest.json",BASE))
    total=0
    for i,row in enumerate(inventory["tensors"]):
        spec,=row["chunks"]
        need(spec["file"]==f"chunk_{i:08d}.npy","sequence")
        raw=c.read(c.REBUILT/spec["file"],8388608,exact=spec["file_bytes"],digest=spec["sha256"])
        need(sha(caller.raw_f32(raw,(row["numel"],)))==row["payload_sha256"],"rebuilt payload")
        total+=len(raw)
    need(total==403322992 and c.base_observation()==w["base_observation_sha256"],"same reassembled input")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--transfer",type=Path)
    ap.add_argument("--comparison",type=Path)
    ap.add_argument("--on-site",action="store_true")
    args=ap.parse_args()
    need(bool(args.transfer)==bool(args.comparison) and not (args.on_site and args.transfer),"matched arguments")
    p=project()
    if args.on_site:
        onsite(p)
    elif args.transfer:
        earlier(p,args.transfer,args.comparison)
    r=p["result"]
    w=r["worker"]
    print(enc(dict(receipt_sha256=REC,prior_records_rehashed=bool(args.on_site or args.transfer),
        original_files_and_rebuilt_base_rehashed=args.on_site,model_run_by_verifier=False,previous_adoption_only=True,
        caller_bytes=w["control_bytes"],events=w["event_bytes"],packet_bytes=p["delivery"]["bytes"],
        generation=w["generation"],cursor=w["cursor"],passed_arrays=r["matched_arrays"],
        entire_npz_matches=r["returned_npz_exact"],new_cases=0,independent_domains=0)).decode())

if __name__=="__main__":
    main()
