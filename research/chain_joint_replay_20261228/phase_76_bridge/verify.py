"""Read receipts and, optionally, a separately pinned compressed input or private native stdout."""
from pathlib import Path
import argparse, ast, hashlib, io, json, math, os, stat, struct, sys, zipfile

HERE=Path(__file__).resolve().parent
EXPORT="850d3f8b0bb74855953de24d0816102ba62eb540ff96c700b02817fc3eba1a8f"
PROCESS="ac6cc14e6532352292d0d127e840f3e06eb9950bed1179042337c0147af75da5"
CASES="537b5d7b3b1d36dec5f2971cb387f66f1a9ad1ca53f44ae5ba94695f4f45a6ca"
PACKAGE="635c5fa3b0b48cc7ad2db8ba8ee1b0814ee2640caf08f51cd0a51ec48d3b81bc"
BRIDGE="6f9c1d5adba582098378573a56cee66a112c15ec"
SOURCE="1a0a14a3b4fd170a77409937f42148fd4593b842a4009c32ac3e3da8366ff234"
SAVED="saved_0p1b_v2"
NAMES=("fresh_tiny",SAVED)

def need(ok,msg):
    if not ok:
        raise ValueError(msg)

def enc(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def sha(b):
    return hashlib.sha256(b).hexdigest()

def read(p,pin=None):
    need(stat.S_ISREG(p.lstat().st_mode) and 0<p.stat().st_size<5000000,"bounded private file")
    b=p.read_bytes()
    need(not pin or sha(b)==pin,"content identity")
    return b

def metadata():
    r=json.loads(read(HERE/"export.json",EXPORT))
    p=json.loads(read(HERE/"process.json",PROCESS))
    need(p["stdout_sha256"]==EXPORT and p["stdout_bytes"]==len(enc(r))+1 and
         p["stderr_bytes"]==110 and p["exit_code"]==0 and p["launched"] and p["audit_recorded"] and
         p["output_complete"] and p["output_durable"] and p["terminal_publication_confirmed"] and
         not (p["timed_out"] or p["reused"] or p["cancelled"] or p["automatic_retry"]),"completed export")
    compile(read(HERE/"export.py",r["code_sha256"]),"export.py","exec")
    need(r["bridge"]==BRIDGE and r["v2_source_sha256"]==SOURCE and r["v2_sources"]==16 and
         r["v1_source_sha256"]!=SOURCE and r["original_sources"]==14 and r["context_changed_fields"]==["source"] and
         r["generation"]==8 and r["cursor"]==[3,7] and r["prior_control_unchanged"] and
         r["verified_return_arrays"]==10 and r["worker_return_sha256"]==r["archived_equivalent_sha256"] and
         r["original_cases_sha256"]!=CASES==r["cases_sha256"] and r["archive_sha256"]==PACKAGE and
         r["archive_bytes"]==66306 and r["unpacked_bytes"]==150841 and len(r["archive_members"])==7 and
         not any(r[k] for k in ("worker_return_stored_separately","extra_body_calls","new_tiny_execution",
                    "native_invocations","fresh_owner_authority","third_party_adoption")),"bounded scope")
    return r

def session(r,path):
    old=json.loads(read(path,r["session_projection_sha256"]))
    owner=old["result"]
    w=owner["worker"]
    need(old["pinned_source_sha1"]==r["base"] and owner["owner_local_report_sha256"]==r["owner_report_sha256"] and
         owner["manifest_sha256"]==r["base_manifest_sha256"] and owner["matched_arrays"]==10 and
         owner["returned_npz_exact"] and owner["child_exit"]==0 and owner["all_expected_fields_from_original_report"] and
         w["control_sha256"]==r["session_control_sha256"] and w["returned_sha256"]==r["worker_return_sha256"] and
         w["packet_sha256"]==r["packet_sha256"] and w["cursor"]==r["cursor"] and w["generation"]==8 and
         w["work"]["forward_event_attempts"]==4,"original reassembly trial")
    return owner

def bits(values):
    return struct.pack("<"+"I"*len(values),*values)

def floats(raw):
    return [x[0] for x in struct.iter_unpack("<f",raw)]

def q24(values):
    return [round(x*(1<<24)) for x in floats(bits(values))]

def nearest(n):
    i,remainder=divmod(abs(n),1<<24)
    if remainder>(1<<23) or remainder==(1<<23) and i%2:
        i+=1
    return -i if n<0 else i

def package(r,path):
    raw=read(path,PACKAGE)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(sorted(z.namelist())==sorted(r["archive_members"]) and
             sum(e.file_size for e in z.infolist())==r["unpacked_bytes"],"seven JSON members")
        docs={}
        for name,summary in r["archive_members"].items():
            b=z.read(name)
            need(summary==[len(b),sha(b)],"member bytes")
            docs[name]=json.loads(b)
    counter=0
    records=docs["CASES.json"]["cases"]
    need([x["name"] for x in records]==list(NAMES) and r["archive_members"]["CASES.json"][1]==CASES,"independent pin")
    for item,width in zip(records,(64,1024)):
        f=docs[item["frame_path"]]
        ctx=item["context"]
        need(f["context"]==ctx and ctx["width"]==width and ctx["generation"]==8 and ctx["start_event"]==3 and
             ctx["steps"]==4 and ctx["source"]==SOURCE and len(f["inputs"])==128 and len(f["hidden"])==width*4 and
             item["frame_sha256"]==r["archive_members"][item["frame_path"]][1],"v2 frame")
        need([p["name"] for p in item["projections"]]==["old","new"],"two views")
        hidden=q24(f["hidden"])
        for spec in item["projections"]:
            projection=docs[spec["path"]]
            need(projection["width"]==width and projection["outputs"]==4 and projection["head"]=="ACT" and
                 all(projection[k]==ctx[k] for k in ("source","profile","checkpoint")) and
                 r["archive_members"][spec["path"]][1]==spec["sha256"],"matrix pins")
            w=q24(projection["weights"])
            b=q24(projection["bias"])
            need(len(w)==width*4 and len(b)==4,"full projection")
            for i in range(4):
                for j in range(4):
                    got=nearest(sum(w[j*width+h]*hidden[i*width+h] for h in range(width)))+b[j]
                    need(got==spec["expected_q24"][i][j] and
                         abs(got/2**24-spec["expected_f32"][i][j])<=0.0002,"fixed numeric reference")
                    counter+=1
    need(counter==64,"all integer references")
    return docs

def arrays(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        result={}
        for item in z.infolist():
            data=z.read(item)
            need(data[:8]==b"\x93NUMPY\x01\x00","typed NPY")
            start=10+int.from_bytes(data[8:10],"little")
            meta=ast.literal_eval(data[10:start].decode("ascii").strip())
            need(meta["descr"]=="<f4" and not meta["fortran_order"] and
                 4*math.prod(meta["shape"])==len(data)-start,"C-order f32")
            result[item.filename[:-4]]=data[start:]
    return result

def onsite(r,docs):
    need(HERE.name=="hepta-hcsn-ce49-native-6f9c1d5a-75","private experiment")
    base=HERE.parent/"hepta-hcsn-ce49-v2-2182140c-run01"
    site=HERE.parent/"hepta-hcsn-ce49-receive-2182140c-71"
    owner=session(r,site/"receipt.json")
    first=HERE/"fixed"/"research/hcsn_continuation_20261228/editing/native_bridge/fixtures"
    original=json.loads(read(first/"CASES.json",r["original_cases_sha256"]))["cases"]
    control,case=docs["CASES.json"]["cases"]
    need(control==original[0] and
         sorted(k for k,v in original[1]["context"].items() if case["context"][k]!=v)==["source"],
         "preserved original fixture and independently bound change")
    for desc in [dict(path=control["frame_path"],sha256=control["frame_sha256"]),*control["projections"]]:
        read(first/desc["path"],desc["sha256"])
    raw=read(base/"evidence_v2_2182140c.zip","a8ec3bace296aa295f6224a7ecc475c86e040947c40f4e14da981f15833925a7")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        get=lambda p:z.read("results_0p1b_v2/"+p)
        report=get("adopt/REPORT.json")
        need(sha(report)==r["owner_report_sha256"],"independent caller record")
        a=json.loads(report)
        call={"expected_binding":a["binding"],"expected_marker_sha256":a["marker_sha256"],
              "expected_next_event_index":a["cursor_at_adoption"]}
        need(sha(enc(call)+b"\n")==r["session_control_sha256"] and a["cursor_at_adoption"]==3,"caller preconditions")
        trans=json.loads(get("adopt/race_1/transition.json"))
        need(sha(get("adopt/race_1/ADOPTED.json"))==a["marker_sha256"] and trans["after_binding"]==a["binding"] and
             trans["source"]==a["source"] and len(a["source"])==16 and sha(enc(a["source"]))==SOURCE,"actual updated source")
        all_source=json.loads(z.read("proof/v2_plan.json"))["sources"]
        for name,spec in all_source.items():
            need(sha(z.read(name))==spec["sha256"]==sha(read(base/name)),"released sources")
        prefix=arrays(get("baseline/BASELINE.npz"))
        tail=get("resume/SUFFIX.npz")
        need(sha(tail)==r["worker_return_sha256"] and tail==get("adopt/SUFFIX.npz"),"exact saved equivalent")
        tail=arrays(tail)
        need({k:sha(v) for k,v in tail.items()}==owner["matched_array_sha256"],"ten array bindings")
        patch=arrays(get("adopt/race_1/head_edit.npz"))
    ctx=case["context"]
    f=docs[case["frame_path"]]
    def state(b,ready):
        return sha(b"hepta.hcsn.native-event-state.v1\0"+enc([24,1,1024])+b+ready)
    need(bits(f["inputs"])==prefix["inputs"][384:] and bits(f["hidden"])==tail["hidden"] and
         ctx["checkpoint"]==a["binding"]["base_manifest_sha256"] and ctx["session"]==a["binding"]["session_id"] and
         ctx["profile"]==sha(enc(a["binding"]["numerical_profile"])) and
         ctx["before_state"]==state(prefix["prefix_b"],prefix["prefix_ready"]) and
         ctx["after_state"]==state(tail["b"],tail["ready"]),"all frame fields")
    for j,p in enumerate(case["projections"]):
        key="old_" if j==0 else ""
        expected=prefix["head.ACT"][48:] if j==0 else tail["head.ACT"]
        q=docs[p["path"]]
        need(bits(q["weights"])==patch[key+"weight"] and bits(q["bias"])==patch[key+"bias"] and
             [x for row in p["expected_f32"] for x in row]==floats(expected) and
             p["expected_q24"]==original[1]["projections"][j]["expected_q24"],"complete head and reference identity")
    read(HERE/"inputs"/(SAVED+".ACTUAL.npz"),r["exported_actual_sha256"])

def native(docs,path):
    rep=json.loads(read(path))
    need(rep["passed"] and len(rep["checks"])==45 and all(c["passed"] for c in rep["checks"]) and len(rep["rows"])==16,
         "native check count")
    maxerr={}
    for record in docs["CASES.json"]["cases"]:
        name=record["name"]
        maxerr[name]=0
        for proj in record["projections"]:
            for i in range(4):
                item,=[v for v in rep["rows"] if v["case"]==name and v["projection"]==proj["name"] and v["row"]==i]
                got=item["output"]
                target=proj["expected_q24"][i]
                err=max(abs(q/2**24-y) for q,y in zip(target,proj["expected_f32"][i]))
                need(item["provenance"]==record["provenance"] and got["features_q24"]==got["echo_q24"]==target and
                     got["negate_q24"]==[-v for v in target] and
                     got["cache_entries"]==got["encode_attempts"]==got["projection_attempts"]==1 and
                     got["shared_allocation"] and got["borrowed_authority_deny_all"] and
                     abs(err-item["maximum_f32_error"])<1e-14 and err<=0.0002,"native row agreement")
                maxerr[name]=max(maxerr[name],err)
    return maxerr

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--session",type=Path)
    p.add_argument("--bundle",type=Path)
    p.add_argument("--on-site",action="store_true")
    p.add_argument("--native-stdout",type=Path)
    args=p.parse_args()
    need(not (args.on_site and (args.bundle or args.session)),"choose one location")
    r=metadata()
    if args.session:
        session(r,args.session)
    docs=package(r,HERE/"native_v2_input.zip" if args.on_site else args.bundle) if args.bundle or args.on_site else None
    if args.on_site:
        onsite(r,docs)
    need(not args.native_stdout or docs is not None,"native output requires source bundle")
    got=native(docs,args.native_stdout) if args.native_stdout else None
    print(enc(dict(bundle=PACKAGE,cases=CASES,prior_receipt_read=args.on_site or bool(args.session),
        original_archive_read=args.on_site,integer_values_rechecked=64 if docs else 0,
        native_stdout_compared=bool(args.native_stdout),native_maximum_errors=got,
        model_started=False,native_launched=False,credentials_created=False)).decode())

if __name__=="__main__":
    main()
