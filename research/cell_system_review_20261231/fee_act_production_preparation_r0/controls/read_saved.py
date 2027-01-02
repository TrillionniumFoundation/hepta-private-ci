"""Independent saved-byte acceptance; no candidate, numerical oracle or native call."""
import struct
from pathlib import Path
import custody as C
import qualification_common as Q
import panel_codec as P

def expected_owned(row):
    a=[bytes.fromhex(row[k]) for k in ("source_hex","output_before_hex","workspace_before_hex")]
    b=[a[0],bytes.fromhex(row["output_after_hex"]),bytes.fromhex(row["workspace_after_hex"])]
    if row["ordinal"] in (8630,8631):
        index=row["ordinal"]-8630
        C.need(len(a[index])==98 and a==b and row["expected_return_code"]==4294967296,"old ABI extent")
        a[index]+=bytes([92])*((1<<20)+1-98);b[index]=a[index]
    c=bytes([199])*32
    if row["ordinal"]==8632:
        shared=bytes.fromhex(row["origin"]["shared_before_hex"])
        C.need(len(shared)==104 and shared[:32]==a[0] and shared[8:]==a[1] and a[2]==b"" and
               row["expected_return_code"]==17179869184,"one real physical alias")
        before=[c+shared+c,c+bytes([93])+c];after=list(before);ranges=[(0,32,32),(0,40,96),(1,32,0)]
    else:
        before=[c+(x or bytes([93]))+c for x in a]
        after=[c+(x or bytes([93]))+c for x in b];ranges=[(i,32,len(x)) for i,x in enumerate(a)]
    return ranges,before,after

def decode_intent(raw):
    C.need(len(raw)>=64,"intent header")
    ordinal,count,code=struct.unpack_from("<IIQ",raw);C.need(count in (2,3),"intent allocation count")
    ranges=[struct.unpack_from("<IIQ",raw,16+16*i) for i in range(3)]
    before=[];wanted=[];at=64
    for _ in range(count):
        C.need(at+8<=len(raw),"intent length")
        n=struct.unpack_from("<Q",raw,at)[0];at+=8
        C.need(65<=n<=1048641 and at+2*n<=len(raw),"complete intent owned allocation")
        before.append(raw[at:at+n]);wanted.append(raw[at+n:at+2*n]);at+=2*n
    C.need(at==len(raw),"intent exact EOF")
    return ordinal,code,ranges,before,wanted

def decode_return(raw):
    C.need(len(raw)>=32,"return header")
    ordinal,count,code=struct.unpack_from("<IIQ",raw);C.need(count in (2,3),"return allocation count")
    ns=int.from_bytes(raw[16:32],"little");at=32;after=[]
    for _ in range(count):
        C.need(at+8<=len(raw),"return length")
        n=struct.unpack_from("<Q",raw,at)[0];at+=8
        C.need(65<=n<=1048641 and at+n<=len(raw),"complete returned allocation")
        after.append(raw[at:at+n]);at+=n
    C.need(at==len(raw),"return exact EOF")
    return ordinal,code,ns,after

def audit_raw(root,rows,formal):
    intents=P.split_records(C.read(root/"raw/INTENTS.bin",16*C.MiB),2*C.MiB+2048)
    returns=P.split_records(C.read(root/"raw/RETURNS.bin",16*C.MiB),2*C.MiB+2048)
    C.need(len(intents)==len(returns)==8633,"all actual raw intents and returns")
    categories={96:0,4294967295:0,4294967296:0,17179869184:0};ns_sum=0;records=[]
    for i,((line,row),ir,rr) in enumerate(zip(rows,intents,returns)):
        io,code,ranges,before,wanted=decode_intent(ir)
        ro,actual,ns,after=decode_return(rr);er,eb,ea=expected_owned(row)
        C.need(io==ro==i and code==actual==row["expected_return_code"],"original ordinal and packed status")
        C.need((ranges,before,wanted,after)==(er,eb,ea,ea),"independent complete buffers/redzones/empty allocation")
        for a,o,n in ranges:C.need(0<=a<len(before) and 0<=o<=len(before[a]) and 0<=n<=len(before[a])-o,"live range")
        C.need(actual in categories,"known exact return class");categories[actual]+=1;ns_sum+=ns
        records.append({"ordinal":i,"original_line":C.pin(line),"intent":C.pin(ir),"return":C.pin(rr),"code":actual})
    C.need(categories=={96:8591,4294967295:39,4294967296:2,17179869184:1},"complete raw counts")
    r=C.strict(C.read(root/"raw/RESULT.json"))
    C.need(r["entered"]==r["returned"]==8633 and r["success"]==8591 and r["core_refusal"]==39 and
        r["abi_extent"]==2 and r["abi_alias"]==1 and r["unexpected"]==0 and r["native_elapsed_ns_sum"]==ns_sum and
        r["source_sha256"]==Q.CORE["sha256"] and r["archive_sha256"]==formal["archive_pins"]["fee_aware_act"]["sha256"] and
        r["retries"]==r["warmups"]==0,"raw summary tied to complete actual captures")
    return records,categories

def audit_typed(root,rows,formal):
    examples=C.strict(C.read(root/"prepared/captured_examples.json"))["rows"]
    C.need(len(examples)==25 and len({r["ordinal"] for r in examples})==25,"25 unique frozen examples")
    originals={r["ordinal"]:r for _,r in rows}
    for r in examples:
        old=originals[r["ordinal"]]
        C.need(r["input_hex"]==old["source_hex"] and r["output_hex"]==old["output_after_hex"] and
               old["expected_return_code"]==96,"fixture is original complete successful row")
    intents=[C.strict(x) for x in C.read(root/"typed/INTENTS.jsonl",16*C.MiB).splitlines()]
    returned=[C.strict(x) for x in C.read(root/"typed/RETURNS.jsonl",16*C.MiB).splitlines()]
    C.need(len(intents)==len(returned)==43 and [x["ordinal"] for x in intents]==
           [x["ordinal"] for x in returned]==list(range(43)),"43 unique typed actual returns")
    expected=[("ACT",r,None) for r in examples]
    for frame,bits,first in (("native_seed.bin",0x3fe0000000000000,8525),
        ("native_t1.bin",0x3fdaaaaaaaaaaaac,8530),("native_t64.bin",0x3f9f0ff4d35661c3,8535)):
        expected.append(("FORECAST",{"frame":frame,"bits":bits},None))
        expected.extend(("ACT",next(r for r in examples if r["ordinal"]==first+j),frame) for j in range(5))
    model=C.read(root/"prepared/model.bin");C.need(len(model)==1712,"full original model")
    last=None;acts=forecasts=0;records=[]
    for i,((kind,w,origin),intent,actual) in enumerate(zip(expected,intents,returned)):
        C.need(intent["kind"]==actual["kind"]==kind,"fixed causal call order")
        C.need(type(actual["elapsed_nanos"]) is int and actual["elapsed_nanos"]>=0,"real elapsed")
        C.need(intent["identity_debug"]==actual["identity_debug"],"actual original typed identity")
        if kind=="ACT":
            C.need(intent["input_hex"]==actual["input_hex"]==actual["request_after_hex"]==w["input_hex"] and
                intent["original_ordinal"]==w["ordinal"] and intent["output_before_hex"]==actual["output_before_hex"]==
                (bytes([165])*96).hex() and actual["output_after_hex"]==w["output_hex"] and
                len(bytes.fromhex(actual["output_after_hex"]))==96,"all96 reply and request bytes")
            C.need(actual["raw_status_debug"]=="Ok(96)" and actual["result_debug"].startswith("Ok(") and
                actual["purpose_debug"]=="DeterministicReplay" and actual["source_sha256"]==Q.CORE["sha256"] and
                actual["archive_sha256"]==formal["archive_pins"]["fee_aware_act"]["sha256"],"actual typed profile")
            if origin is None:C.need("SuppliedBits" in intent["identity_debug"],"supplied bits provenance")
            else:
                C.need(last is not None and last["frame"]==origin and bytes.fromhex(intent["input_hex"])[16:24]==
                    bytes.fromhex(last["output"]) and last["identity"] in intent["identity_debug"],
                    "same actual causal probability and complete forecast identity")
            acts+=1
        else:
            frame=C.read(root/"prepared"/w["frame"]);C.need(len(frame)==17584,"full original frame")
            request=b"GPFCRV1\0"+(1).to_bytes(8,"little")+bytes(16)+model+frame
            C.need(intent["input_hex"]==actual["input_after_hex"]==request.hex() and
                intent["frame_hex"]==actual["frame_after_hex"]==frame.hex() and
                intent["model_hex"]==actual["model_after_hex"]==model.hex(),"all model/state/request bytes unchanged")
            C.need(actual["output_hex"]==w["bits"].to_bytes(8,"little").hex() and
                actual["archive_sha256"]==formal["archive_pins"]["gaussian_pairwise_forecast"]["sha256"] and
                actual["result_debug"].startswith("Ok("),"actual original forecast8bytes")
            last={"frame":w["frame"],"output":actual["output_hex"],"identity":actual["identity_debug"]};forecasts+=1
        records.append({"ordinal":i,"kind":kind,"intent":C.pin(C.encode(intent)),"return":C.pin(C.encode(actual))})
    r=C.strict(C.read(root/"typed/RESULT.json"))
    C.need(acts==r["actual_ACT_calls"]==40 and forecasts==r["actual_forecast_calls"]==3 and r["records"]==43 and
        r["new_samples"]==r["owner_calls"]==r["automatic_retries"]==r["warmups"]==0,"complete typed counts")
    return records

def main(capsule,msha,evidence):
    capsule,manifest,_,_=Q.load_capsule(capsule,msha);root=Path(evidence).resolve(strict=True)
    for name in ("MATHEMATICAL_EXPECTATIONS_R2.zip","captured_examples.json","model.bin",
                 "native_seed.bin","native_t1.bin","native_t64.bin"):
        C.need(C.pin(C.read(root/"prepared"/name,16*C.MiB))==manifest["files"]["inputs/"+name],
               "same frozen original input "+name)
    rows=P.original_records(C.read(root/"prepared/MATHEMATICAL_EXPECTATIONS_R2.zip",C.MiB))
    formal=C.strict(C.read(root/"FORMAL_BINDING.json"))
    C.need(formal["modules"]==194 and formal["platform_components"]==2 and formal["production_extent"]==1048576,
           "actual complete production profile")
    raw,categories=audit_raw(root,rows,formal);typed=audit_typed(root,rows,formal)
    for label in ("raw_8633","typed_43"):
        r=C.strict(C.read(root/"stages"/(label+".receipt.private.json"),4*C.MiB))
        C.need(r["returncode"]==0 and r["failure"] is None and r["reaped"] is True and
               r["complete_original_group_closed"] is True,"original returned and reaped child")
        for stream in ("stdout","stderr"):
            C.need(Q.stream_pin(root/"stages"/(label+"."+stream),32*C.MiB)==r[stream],"full original streams")
    C.save(root/"SAVED_REVIEW_RESULT.json",{"schema":"fee-act.production.saved-review.r0","status":"passed",
        "raw_call_count":8633,"raw_classes":{str(k):v for k,v in categories.items()},"typed_ACT_calls":40,
        "typed_forecast_calls":3,"raw_records":raw,"typed_records":typed,"new_native_calls":0,
        "new_mathematical_oracle_calls":0,"new_samples":0,"owner_authority":False,
        "scope":"saved expected bytes, actual buffers and identities; outer and final Actions acceptance remain separate"},8*C.MiB)
