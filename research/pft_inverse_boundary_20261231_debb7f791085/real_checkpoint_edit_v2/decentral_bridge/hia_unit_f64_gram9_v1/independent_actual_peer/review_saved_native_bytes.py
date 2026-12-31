"""Review stored native allocations and frozen oracles without invoking native code."""
import argparse, hashlib, io, json, pathlib, struct, time, zipfile
ARCHIVE_SHA="3b6cc81969c83bb1f33b04729a9b3b528c550110faaea176abcece3f2b4e28ec"
PROTOCOL_SHA="6c508369bce379e29cb500d67df665c0c8e79ec7e532d2e988b67a94f7412279"
U64=(1<<64)-1
SLOTS=561
EXTENT=46656
CANONICAL_BYTES=44880
def sha(raw): return hashlib.sha256(raw).hexdigest()
def ident(raw): return {"bytes":len(raw),"sha256":sha(raw)}
def need(ok,msg):
    if not ok: raise ValueError(msg)
def decoded(work,m,k):
    need(len(work)==EXTENT,"workspace length")
    words=struct.unpack_from("<5610Q",work); signs=words[:SLOTS]; digits=words[SLOTS:]
    need(all(x in (0,1,U64) for x in signs),"sign words")
    need(all(0<=x<1<<31 for x in digits),"radix words")
    used=k*(k+1)//2; values=[]
    for i in range(SLOTS):
        part=digits[9*i:9*i+9]
        need(part[8]<32 and ((signs[i]==0)==(not any(part))),"top bound and signed zero")
        value=sum(x<<(31*j) for j,x in enumerate(part))
        value=-value if signs[i]==U64 else value
        if i>=used: need(value==0,"unused slot")
        else:
            need(abs(value)<=m*((1<<124)-1)**2,"source domain bound")
            values.append(value)
    at=0
    for j in range(k):
        need(values[at]>=0,"nonnegative Gram diagonal"); at+=k-j
    return tuple(values)
def packed_source(rows):
    m=len(rows); k=len(rows[0]); vals=[m,k]
    for row in rows:
        need(len(row)==k,"rectangular source")
        for txt in row:
            x=int(txt); need(str(x)==txt,"canonical source decimal")
            if x==0: vals.append(0);continue
            mag=abs(x);shift=(mag&-mag).bit_length()-1;odd=mag>>shift
            need(odd.bit_length()<=53 and odd&1 and shift<=123 and mag.bit_length()<=124,"source domain")
            vals.append(odd|(shift<<53)|((x<0)<<60))
    return struct.pack("<"+"Q"*len(vals),*vals)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",required=True);p.add_argument("--gates",required=True);p.add_argument("--out",required=True)
    a=p.parse_args(); started=time.monotonic();cpu=time.process_time()
    raw=pathlib.Path(a.archive).read_bytes();need(len(raw)==899199 and sha(raw)==ARCHIVE_SHA,"whole original ZIP")
    z=zipfile.ZipFile(io.BytesIO(raw)); names=z.namelist()
    need(len(names)==len(set(names))==300,"unique members")
    manifest=json.loads(z.read("ARCHIVE_MANIFEST.private.json"))
    rows=manifest["files"];need(len(rows)==299,"manifest count")
    need({r["path"] for r in rows}==set(names)-{"ARCHIVE_MANIFEST.private.json"},"exact manifest namespace")
    total=0
    for r in rows:
        name=pathlib.PurePosixPath(r["path"])
        need(not name.is_absolute() and ".." not in name.parts,"safe member")
        body=z.read(r["path"]);need(ident(body)=={k:r[k] for k in ("bytes","sha256")},"member bytes")
        total+=len(body)
    pr=z.read("candidate/protocol.private.json");need(sha(pr)==PROTOCOL_SHA,"fixed protocol")
    protocol=json.loads(pr)
    for phase in ("prepare","build","qualify","actual"):
        for name in ("result.private.json","terminal.private.json"):
            need(z.read("candidate/run/"+phase+"/"+name)==(pathlib.Path(a.gates)/phase/name).read_bytes(),"matches reviewed original phase")
    def allocation(phase,row,payload,valid):
        base="candidate/run/"+phase+"/"
        need(row["allocation_bytes_each"]==46704,"fixed backing size")
        ins=z.read(base+row["input_allocation_artifact"]["path"])
        outs=z.read(base+row["output_allocation_artifact"]["path"])
        need(ident(ins)=={k:row["input_allocation_artifact"][k] for k in ("bytes","sha256")},"input allocation SHA")
        need(ident(outs)=={k:row["output_allocation_artifact"][k] for k in ("bytes","sha256")},"output allocation SHA")
        ino=row["input_offset"];outo=row["output_offset"]
        need(ino in (16,17) and outo in (16,19),"declared alignment offsets")
        original=bytearray(b"\xd3"*16+b"\xcc"*(EXTENT+16)+b"\xe7"*16)
        original[ino:ino+len(payload)]=payload
        initial_out=b"\xd3"*16+b"\xa5"*(EXTENT+16)+b"\xe7"*16
        need(ins==bytes(original),"entire input allocation unchanged")
        if valid:
            need(outs[:outo]==initial_out[:outo] and outs[outo+EXTENT:]==initial_out[outo+EXTENT:],"all output exterior bytes")
        else:need(outs==initial_out,"refusal entire output unchanged")
        work=outs[outo:outo+EXTENT]
        need(ident(payload)==row["input_payload_identity"] and ident(work)==row["workspace_identity"],"payload/workspace binding")
        need(sha(work[:CANONICAL_BYTES])==row["canonical_prefix_sha256"],"canonical prefix binding")
        return work
    fixture=json.loads(z.read("candidate/run/prepare/fixtures.private.json"))
    native=json.loads(z.read("candidate/run/qualify/NATIVE_CALLS.private.json"))
    need(len(fixture["cases"])==len(native["calls"])==native["native_invocations"]==66,"qualification calls")
    valid=refused=0;qual_terms=0
    for i,(case,row) in enumerate(zip(fixture["cases"],native["calls"]),1):
        need(row["index"]==i and row["label"]=="qualification/"+case["name"],"case binding")
        code=(case["expected_abi"]<<32)|case["expected_core"]
        need(row["packed_status"]==code and row["ABI_status"]==case["expected_abi"]
             and row["Core_status"]==case["expected_core"],"exact ABI/core status")
        good=case["kind"]=="valid";work=allocation("qualify",row,bytes.fromhex(case["input_hex"]),good)
        if good:
            oracle=z.read("candidate/run/prepare/"+case["oracle"]["path"])
            need(ident(oracle)=={k:case["oracle"][k] for k in ("bytes","sha256")},"frozen oracle bytes")
            need(work[:CANONICAL_BYTES]==oracle,"entire canonical prefix equals stored oracle")
            qual_terms+=len(decoded(work,case["m"],case["k"]));valid+=1
        else:refused+=1
    need((valid,refused)==(24,42),"24 valid and 42 refusals")
    result=json.loads(z.read("candidate/run/actual/result.private.json"))
    nc=json.loads(z.read("candidate/run/actual/NATIVE_CALLS.private.json"))
    need(nc["native_invocations"]==len(nc["calls"])==10,"actual call count")
    byparent={};observations=[]
    for p in result["parents"]:
        spec=next(r for r in protocol["records"] if r["header"]["parent"]==p["parent"])
        inp=z.read(spec["path"]);need(ident(inp)=={k:spec[k] for k in ("bytes","sha256")},"original B source bytes")
        payload=packed_source(json.loads(inp)["signed_rows"])
        wire=z.read("candidate/run/actual/"+p["parent"]+".wide.private.json")
        need(ident(wire)=={"bytes":p["output_bytes"],"sha256":p["output_sha256"]},"stored exact wide output")
        values=tuple(int(v) for v in json.loads(wire)["upper_triangle_integer_decimals"])
        need(len(values)==528,"32-column upper triangle")
        byparent[p["parent"]]=(payload,values);observations.append({"parent":p["parent"],"output":ident(wire)})
    actual_terms=0
    for i,row in enumerate(nc["calls"],1):
        parent=row["label"].split("/")[1];payload,expected=byparent[parent]
        need(row["index"]==i and row["packed_status"]==0,"actual index/status")
        work=allocation("actual",row,payload,True);values=decoded(work,32,32)
        need(values==expected,"independent decoding matches stored exact wide integers")
        actual_terms+=len(values)
    out={"schema":"pft.unit9.stored-native-byte-independent-review.v1","status":"ALL_STORED_NATIVE_BYTES_AND_ORACLES_MATCH",
         "archive":ident(raw),"manifest_members":299,"manifest_total_bytes":total,
         "qualification_valid":valid,"qualification_refusals":refused,
         "full_allocations_checked":152,"stored_qualification_values_checked":qual_terms,
         "stored_actual_values_checked":actual_terms,"actual_calls_checked":10,"parents":observations,
         "new_native_invocations":0,"new_Gram_evaluations":0,"new_model_calls":0,
         "scope":"Saved bytes and previously frozen oracles; no compiler, native load or Gram evaluation",
         "review_cpu_seconds":time.process_time()-cpu,"review_wall_seconds":time.monotonic()-started}
    dest=pathlib.Path(a.out);dest.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
    print(json.dumps(out,sort_keys=True))
if __name__=="__main__":main()

