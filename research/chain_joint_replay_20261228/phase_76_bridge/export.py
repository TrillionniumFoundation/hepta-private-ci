"""Create one new pinned native input from an already completed local v2 session. No model execution."""
from pathlib import Path
import hashlib, json, os, stat, sys, tempfile, zipfile, io

HOME=Path(__file__).resolve().parent
FIXTURE_SOURCE=HOME/"fixed"
ROOT=HOME.parent/"hepta-hcsn-ce49-v2-2182140c-run01"
RECEIVER=HOME.parent/"hepta-hcsn-ce49-receive-2182140c-71"
SITE=HOME.parent/"hepta-hcsn-ce49-shards-2182140c-68"
ORIG=ROOT/"results_0p1b_v2"
FAMILY="tools/hcsn/editing_continuation_20261228/"
ORIGINAL_FIXTURES="research/hcsn_continuation_20261228/editing/native_bridge/fixtures/"
BRIDGE="6f9c1d5adba582098378573a56cee66a112c15ec"
BASELINE="2182140cc7345f7901e5e6541736449bcb6163ce"
ARCHIVE="a8ec3bace296aa295f6224a7ecc475c86e040947c40f4e14da981f15833925a7"
SITE_RECORD="c84e75a823bd1f68c04e40b38a6d728624e394084f7218a4eca65bbe615f4658"
V2_SOURCE="1a0a14a3b4fd170a77409937f42148fd4593b842a4009c32ac3e3da8366ff234"
V1_SOURCE="870d1973bd95b3b065287a0bad221cf9a538680e16ca442c44696118d9171643"
TRANSFER="d096d0ebed4a021e4419afdfffee81dcc8ccc5f63de5578fa370443c484b1473"
PAIRED="82322cf80b9ee55f4e47b71b01bc90440a1ef9ca59d557ff7ca292673f207969"
PINNED={"tools/hcsn/editing_continuation_20261228/native_bridge/produce.py":{"sha256":"fc22e69820857caf3d73ef07c13fe67e421711fb943d56256fe88f09f91183cb","blob":"ce0506ac749f3ab320be1ac000d8cebfdd29e6c3","bytes":9110},"tools/hcsn/editing_continuation_20261228/native_bridge/PROTOCOL.json":{"sha256":"898e2b2536e719e4206ba68a8508e509175b7983da6fcf681ceae5733c5b6c85","blob":"24547bbb096b6c4ff584922ba55a2a3446f65598","bytes":4686},"tools/hcsn/editing_continuation_20261228/verify_collection.py":{"sha256":"07200282ce358235f79161d78caf7ae22fc73d2f23031545543407c18e2e18f2","blob":"a4ac3c9ab0eac790f82b30c27d9e125a096dbbaa","bytes":7467},"research/hcsn_continuation_20261228/editing/native_bridge/fixtures/CASES.json":{"sha256":"3224d37b9ef94dabdcc7b0d9ca8827947038382ad471ba00f31208db53a17f71","blob":"efada0ca2cba4a8703f5965b55253144e6b338a4","bytes":3958},"research/hcsn_continuation_20261228/editing/native_bridge/fixtures/fresh_tiny.frame.json":{"sha256":"d4347344f116dee28645ca31e12d92d8a81ec21c3720ce145dfcc5e72323e783","blob":"a17f7dbcae5b1589b3adb6907ac1a34652395428","bytes":4787},"research/hcsn_continuation_20261228/editing/native_bridge/fixtures/fresh_tiny.old.projection.json":{"sha256":"619e5fa5740e88476b1f9b1015aca8ed3b2a6e94c7eb7dc22cb2416594b3150d","blob":"9911dddd3240daa94c06354cc0d3ba14236d0ee6","bytes":3159},"research/hcsn_continuation_20261228/editing/native_bridge/fixtures/fresh_tiny.new.projection.json":{"sha256":"13274a933ac4426fcedb35f1128f03d9cbd07afe9c94d385ef1f2a220f794c62","blob":"7711656d4994a8e3b71e81ba1bf5db0fbfe17a8f","bytes":3166}}

def need(ok,msg):
    if not ok:
        raise ValueError(msg)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def enc(v):
    return json.dumps(v,sort_keys=True,allow_nan=False,separators=(",",":")).encode()

def checked(path,digest=None):
    st=path.lstat()
    need(stat.S_ISREG(st.st_mode) and path.resolve()==path and st.st_size<=5_000_000,"fixed file")
    data=path.read_bytes()
    need(len(data)==st.st_size and (digest is None or sha(data)==digest),"file hash")
    return data

def save(path,data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    need(checked(path)==data,"durable output")

def pinned():
    for path,spec in PINNED.items():
        raw=checked(FIXTURE_SOURCE/path,spec["sha256"])
        need(len(raw)==spec["bytes"] and hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw,
               usedforsecurity=False).hexdigest()==spec["blob"],"frozen project object")

def main():
    need(sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize,"isolated release tools")
    need(HOME.name=="hepta-hcsn-ce49-native-6f9c1d5a-75" and HOME==Path.cwd(),"test directory")
    pinned()
    projection=json.loads(checked(RECEIVER/"receipt.json",SITE_RECORD))
    pre=projection["preflight"]
    run=projection["result"]
    worker=run["worker"]
    need(projection["pinned_source_sha1"]==BASELINE and projection["receiver_succeeded"] and
         projection["delivery_succeeded"] and run["child_exit"]==0 and run["matched_arrays"]==10 and
         run["returned_npz_exact"] and worker["cursor"]==[3,7] and worker["generation"]==8 and
         worker["one_rebuilt_checkpoint"] and worker["all_bytes_verified"] and
         worker["work"]["forward_event_attempts"]==4 and worker["work"]["checkpoint_load_attempts"]==1,"v2 run")
    for path,h in pre["hashes"].items():
        checked(RECEIVER/path,h)
    plan=json.loads(checked(RECEIVER/"v2_plan.json"))
    need(len(plan["sources"])==20 and plan["commit"]==BASELINE and sha(enc(plan["sources"]))==worker["source_pinset_sha256"],"code closure")
    for path,pin in plan["sources"].items():
        checked(ROOT/path,pin["sha256"])
    checked(SITE/"first/transfer.json",TRANSFER)
    checked(SITE/"replay/compare.json",PAIRED)
    checked(SITE/"first/reconstructed/manifest.json",run["manifest_sha256"])
    # Import the unchanged trusted caller helper and the exact upstream producer.
    sys.path[:0]=[str(RECEIVER),str(FIXTURE_SOURCE),str(ROOT)]
    import caller
    import checks as prior
    import numpy as np
    from tools.hcsn.editing_continuation_20261228.native_bridge import produce
    from tools.hcsn.editing_continuation_20261228 import session_v2
    need(Path(produce.__file__).resolve()==FIXTURE_SOURCE/FAMILY/"native_bridge/produce.py" and
         Path(session_v2.__file__).resolve()==ROOT/FAMILY/"session_v2.py","module provenance")
    need(not session_v2.WORK and prior.storage_observation()==worker["packet_sha256"] and
         prior.base_observation()==worker["base_observation_sha256"],"receiver bindings")
    control,events,prefix=caller.trusted()
    trusted=json.loads(control)
    need(sha(control)==worker["control_sha256"] and sha(events)==worker["event_sha256"] and
         prefix==worker["live_state_sha256"] and trusted["expected_next_event_index"]==3,"original independent caller")
    with zipfile.ZipFile(io.BytesIO(checked(ROOT/"evidence_v2_2182140c.zip",ARCHIVE))) as z:
        def from_archive(k,digest=None):
            b=checked(ORIG/k,digest)
            need(z.read("results_0p1b_v2/"+k)==b,"original archived bytes")
            return b
        authority=json.loads(from_archive("adopt/REPORT.json",run["owner_local_report_sha256"]))
        base=from_archive("baseline/BASELINE.npz",run["trace_sha256"])
        suffix=from_archive("resume/SUFFIX.npz",worker["returned_sha256"])
        need(suffix==from_archive("adopt/SUFFIX.npz",run["reference_npz_sha256"]),"exact archived equivalent")
        parts={}
        for name in prior.FILES:
            parts[name]=checked(prior.INBOX/name)
            need(parts[name]==from_archive("adopt/race_1/"+name),"five transferred objects")
    need(trusted["expected_marker_sha256"]==authority["marker_sha256"]==sha(parts["ADOPTED.json"]) and
         json.loads(parts["ADOPTED.json"])["transition_sha256"]==sha(parts["transition.json"]),"recorded marker")
    tr=json.loads(parts["transition.json"])
    binding=trusted["expected_binding"]
    source=session_v2.sources()
    need(binding==authority["binding"]==tr["after_binding"] and source==tr["source"]==authority["source"] and
         len(source)==16 and sha(enc(source))==V2_SOURCE and tr["next_event_index"]==3 and
         sha(enc(tr["after_identity"]))==worker["session_identity_sha256"],"v2 adoption")
    need(binding["head_edit"]=={"manifest_sha256":sha(parts["head_edit.json"]),"arrays_sha256":sha(parts["head_edit.npz"])}
         and tr["state_sha256"]==sha(parts["state.npz"]),"bound arrays")
    def arrays(b):
        with np.load(io.BytesIO(b),allow_pickle=False) as q:
            return {k:q[k] for k in q.files}
    b=arrays(base)
    s=arrays(suffix)
    patch=arrays(parts["head_edit.npz"])
    need({k:sha(v.tobytes()) for k,v in s.items()}==run["matched_array_sha256"] and
         events==b["inputs"][:,3:].tobytes() and
         [sha(b["prefix_"+k].tobytes()) for k in ("b","ready")]==prefix,"session input and 10 returned arrays")
    for typ in ("weight","bias"):
        key="heads.ACT."+typ
        need(sha(patch[typ].tobytes())==tr["after_identity"]["heads"][key] and
             sha(patch["old_"+typ].tobytes())==tr["before_identity"]["heads"][key],"head tensors")
    fixtures=FIXTURE_SOURCE/ORIGINAL_FIXTURES
    old=checked(fixtures/"CASES.json")
    tiny,v1=json.loads(old)["cases"]
    need(tiny["name"]=="fresh_tiny" and v1["name"]=="saved_0p1b" and v1["context"]["source"]==V1_SOURCE,
         "original control and v1 comparison")
    need(sha(enc({k:v for k,v in source.items() if k not in ("session_v2.py","READBACK_V2.json")}))==V1_SOURCE,"14 to 16")
    # The original test's tiny case stays completely unchanged. Its historical
    # provenance text describes that earlier run. This invocation only exports.
    output=HOME/"inputs"
    output.mkdir(mode=0o700,exist_ok=False)
    for desc in [dict(path=tiny["frame_path"],sha256=tiny["frame_sha256"]),*tiny["projections"]]:
        save(output/desc["path"],checked(fixtures/desc["path"],desc["sha256"]))
    item=produce.export_case(output,"saved_0p1b_v2",
         "v2 saved replay from archived resume bytes matching the separate reassembled-base receiver output; no new body run",
         b,s,patch,binding,source,b["head.ACT"][0,3:])
    need(item["context"]["source"]==V2_SOURCE and item["context"]["generation"]==8 and
         item["context"]["start_event"]==3 and item["context"]["width"]==1024 and
         item["frame_sha256"]!=v1["frame_sha256"],"new frame")
    for new,previous in zip(item["projections"],v1["projections"]):
        need(new["sha256"]!=previous["sha256"] and new["expected_q24"]==previous["expected_q24"] and
             new["expected_f32"]==previous["expected_f32"] and new["name"]==previous["name"],"same numeric reference")
    cases_id=produce.write(output/"CASES.json",{"cases":[tiny,item]})
    need(cases_id!=sha(old) and cases_id==sha(checked(output/"CASES.json")),"new independent CASES pin")
    need(dict(session_v2.WORK)=={"source_identity_calls":1},"export only")
    selected=sorted(x.name for x in output.iterdir() if x.suffix==".json")
    need(len(selected)==7,"exact transport set")
    package=io.BytesIO()
    identities={}
    with zipfile.ZipFile(package,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name in selected:
            contents=checked(output/name)
            identities[name]=[len(contents),sha(contents)]
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o600<<16
            z.writestr(info,contents)
    data=package.getvalue()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        need(z.namelist()==selected and all(z.read(k)==checked(output/k) for k in selected),"delivery bytes")
    changed_context_keys=sorted(k for k in item["context"] if item["context"][k]!=v1["context"][k])
    receipt={"bridge":BRIDGE,"base":BASELINE,"code_sha256":sha(checked(Path(__file__))),
      "original_cases_sha256":sha(old),"cases_sha256":cases_id,"prior_control_unchanged":True,
      "extra_body_calls":0,"new_tiny_execution":False,"native_invocations":0,"model_weights_generated":False,
      "fresh_owner_authority":False,"third_party_adoption":False,"v1_source_sha256":V1_SOURCE,
      "v2_source_sha256":V2_SOURCE,"original_sources":14,"v2_sources":len(source),
      "source_only_additions":["READBACK_V2.json","session_v2.py"],"context_changed_fields":changed_context_keys,
      "owner_report_sha256":run["owner_local_report_sha256"],"session_control_sha256":sha(control),
      "session_projection_sha256":SITE_RECORD,"packet_sha256":worker["packet_sha256"],
      "base_manifest_sha256":run["manifest_sha256"],"worker_return_sha256":worker["returned_sha256"],
      "archived_equivalent_sha256":sha(suffix),"worker_return_stored_separately":False,
      "verified_return_arrays":len(s),"fresh_case_name":item["name"],"cursor":[3,7],"generation":8,
      "match_v1_reference_values":True,"original_frame_sha256":v1["frame_sha256"],"frame_sha256":item["frame_sha256"],
      "exported_actual_sha256":sha(checked(output/"saved_0p1b_v2.ACTUAL.npz")),
      "archive_sha256":sha(data),"archive_bytes":len(data),"unpacked_bytes":sum(v[0] for v in identities.values()),
      "archive_members":identities}
    pinned()
    save(HOME/"native_v2_input.zip",data)
    save(HOME/"export.json",enc(receipt)+b"\n")
    return receipt

if __name__=="__main__":
    os.umask(0o077)
    print(enc(main()).decode())
