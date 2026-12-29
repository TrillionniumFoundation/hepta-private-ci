"""Read-only verification of a numeric receipt. This reader needs only the standard library."""
from pathlib import Path
import argparse, hashlib, json, math, stat

HERE=Path(__file__).resolve().parent
PROOF="96f4ae72a6dd7ac3da614d1c0102eda1fa36839608613cf55a0aabb1d3eb401d"
STATUS="f70312c88fc11f065d49df3fb9fa0bdecfe9c9a804231f4022a871bc10aeba25"
SCRIPT="4d63a6d6f0165e612e1301316145d1ae8f21c329331f5982f158e34806c87048"
MANIFEST="c66770794b9e197677d8e43bf996466c7853e254d4507988b661f2087361b55c"
TRANSFER="d096d0ebed4a021e4419afdfffee81dcc8ccc5f63de5578fa370443c484b1473"
COMPARE="82322cf80b9ee55f4e47b71b01bc90440a1ef9ca59d557ff7ca292673f207969"

def need(ok,why):
    if not ok:
        raise ValueError(why)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def enc(v,sort=True):
    return json.dumps(v,sort_keys=sort,separators=(",",":"),allow_nan=False).encode()

def pin(path,digest):
    need(stat.S_ISREG(path.lstat().st_mode) and 0<path.stat().st_size<5000000,"regular input")
    b=path.read_bytes()
    need(sha(b)==digest,"input hash")
    return b

def expected():
    # Release-specific parameter inventory, cross-checked against every original header in site mode.
    tensors=[]
    def add(label,rows,cols):
        tensors.extend(((label+".weight",[rows,cols]),(label+".bias",[rows])))
    add("input_projection",1024,32)
    for i in range(24):
        for role in ("drive","time","gate","out"):
            add("blocks."+str(i)+"."+role,1024,1024)
    for head in ("PERC","MEM","PRED","CTRL","VERIFY","ACT","LEARN"):
        add("heads."+head,4,1024)
    need(len(tensors)==len(set(k for k,v in tensors))==208,"inventory")
    big=[i for i,(_,s) in enumerate(tensors) if s==[1024,1024]]
    groups=[big[i:i+8] for i in range(0,96,8)]
    groups[-1].extend(i for i in range(len(tensors)) if i not in big)
    return tensors,groups

def origin(receipt,path1,path2):
    a=json.loads(pin(path1,TRANSFER))
    b=json.loads(pin(path2,COMPARE))
    need(a["manifest"]==MANIFEST and b["transfer"]==TRANSFER and a["local_only"] and
         a["independent_domains"]==b["independent_domains"]==0 and not b["approved"],"local project")
    need(a["bytes"]==receipt["npy_bytes"]==sum(a["lengths"]) and len(a["lengths"])==208,"original sizes")
    need(sorted(t["omitted"] for t in a["trials"])==[0,1,2] and all(
         t["sha256_verified_files"]==t["sha256_verified_payloads"]==208 and
         t["repair_sha256"]==a["digests"][t["omitted"]] for t in a["trials"]),"previous reassembly")
    need(b["reassembled"]["reports"]["baseline"]["checkpoint"]==MANIFEST and
         len(b["equal"])==6 and all(b["equal"].values()),"prior baseline")
    return a["lengths"]

def preflight():
    proc=json.loads(pin(HERE/"process.json",STATUS))
    raw=pin(HERE/"receipt.json",PROOF)
    r=json.loads(raw)
    need(proc["stdout_sha256"]==PROOF and proc["stdout_bytes"]==len(raw) and
         proc["launched"] and proc["audit_recorded"] and proc["output_complete"] and proc["output_durable"] and
         proc["terminal_publication_confirmed"] and proc["exit_code"]==proc["stderr_bytes"]==0 and
         not any(proc[k] for k in ("reused","automatic_retry","cancelled","timed_out")),"original process")
    compile(pin(HERE/"roundtrip.py",SCRIPT),"roundtrip.py","exec")
    need(r["script_sha256"]==SCRIPT and r["manifest_sha256"]==MANIFEST and r["transfer_sha256"]==TRANSFER
         and r["comparison_sha256"]==COMPARE and r["safetensors"]==[0,8,0]
         and r["numpy"]==[2,4,1] and r["python"]==[3,14,4] and len(r["stored_record_sha256"])==3,"producer pins")
    need(r["pack_count"]==len(r["packs"])==12 and r["reverse_exact_files"]==r["unique_keys"]==208 and
         r["original_stable_files"]==209 and r["temporary_containers_deleted"] and r["separate_process"] and
         not any(r[k] for k in ("model_executed","generated_checkpoint","training","external_transfer",
                                "tmt1_claim","different_trust_domains")),"scope of run")
    return r

def verify(onsite=False,transfer=None,comparison=None,locate=()):
    r=preflight()
    tensors,groups=expected()
    need(sha(enc(groups))==r["groups_sha256"],"grouping")
    need(len(set(locate))==len(locate) and all(0<=n<208 for n in locate),"allowed indices")
    root=None
    if onsite:
        need(HERE.name=="hepta-hcsn-ce49-format-2182140c-74","fixed measured project")
        earlier=HERE.parent/"hepta-hcsn-ce49-shards-2182140c-68"
        root=earlier/"first"/"reconstructed"
        need(root.is_dir() and root.resolve()==root,"same original root")
        transfer=earlier/"first"/"transfer.json"
        comparison=earlier/"replay"/"compare.json"
        rows=json.loads(pin(root/"manifest.json",MANIFEST))["tensors"]
        need(len(rows)==208,"all tensors")
        spec=[]
        for i,(k,shape) in enumerate(tensors):
            v=rows[i]
            c,=v["chunks"]
            need(v["name"]==k and v["shape"]==shape and v["dtype"]=="<f4" and v["numel"]==math.prod(shape)
                 and c["file"]==f"chunk_{i:08d}.npy" and c["offset"]==0 and c["count"]==v["numel"],"original layout")
            spec.append([i,k,shape,v["dtype"],c["file"],c["count"],v["payload_sha256"]])
        need(sha(enc(spec))==r["tensor_spec_sha256"],"full historical specification")
    if transfer:
        lengths=origin(r,transfer,comparison)
        need(lengths==[128+4*math.prod(s) for _,s in tensors],"same previous tensor lengths")
    positions=[]
    total=header_bytes=payload_bytes=0
    sizes=[]
    for j,(g,p) in enumerate(zip(groups,r["packs"])):
        order=sorted(g,key=lambda i:tensors[i][0])
        need(p["manifest_indices_in_data_order"]==order and p["index"]==j and
             len(order)==p["count"]==p["verified_keys"]==p["verified_shapes"]==p["verified_f32"],"same named rows")
        layout={}
        description=[]
        offset=0
        for i in order:
            k,shape=tensors[i]
            end=offset+4*math.prod(shape)
            description.append([i,k,shape,"F32",offset,end])
            layout[k]={"dtype":"F32","shape":shape,"data_offsets":[offset,end]}
            offset=end
        need(sha(enc(description))==p["name_axes_dtype_offsets_sha256"] and offset==p["payload_bytes"],"axes and offsets")
        text=enc(layout,False)
        header=text.ljust((len(text)+7)//8*8,b" ")
        frame=len(header).to_bytes(8,"little")+header
        need(p["ordered_header_reencoded"] and len(header)==p["header_bytes"] and sha(header)==p["header_sha256"] and
             p["header_prefix_bytes"]==8 and p["overhead_bytes"]==len(frame),"actual JSON header and prefix")
        need(offset+len(frame)==p["container_bytes"] and p["reversed_npy_bytes"]==offset+128*len(g),"package length")
        for i,k,shape,_,lo,hi in description:
            if i in locate:
                positions.append(dict(manifest_index=i,key=k,shape=shape,pack_index=j,bytes=hi-lo,
                                      start_inclusive=len(frame)+lo,end_exclusive=len(frame)+hi))
        if root is not None:
            # Never materialize a second set of containers. Rehash the observed byte sequence directly.
            full=hashlib.sha256(frame)
            payload=hashlib.sha256()
            pairs=[]
            for i in order:
                entry=rows[i]
                c,=entry["chunks"]
                data=pin(root/c["file"],c["sha256"])
                need(data[:8]==b"\x93NUMPY\x01\x00" and int.from_bytes(data[8:10],"little")==118 and
                     len(data)==c["file_bytes"]==128+4*entry["numel"],"bound NPY")
                part=memoryview(data)[128:]
                need(sha(part)==entry["payload_sha256"],"bound payload")
                full.update(part)
                payload.update(part)
                pairs.append([i,c["sha256"],entry["payload_sha256"]])
            need(full.hexdigest()==p["file_sha256"] and payload.hexdigest()==p["data_sha256"] and
                 sha(enc(pairs))==p["reverse_pairs_sha256"],"file, payload, reconstructed source")
        sizes.append(p["container_bytes"])
        total+=p["container_bytes"]
        header_bytes+=len(frame)
        payload_bytes+=offset
    need(total==r["container_bytes"]==403314928 and header_bytes==r["header_prefix_and_json_bytes"]==18560 and
         payload_bytes==r["payload_bytes"]==403296368 and total==payload_bytes+header_bytes,"totals")
    need(r["npy_bytes"]==payload_bytes+208*128 and r["npy_bytes"]-total==r["original_minus_pack_bytes"]==8064 and
         r["manifest_bytes"]==157826 and r["container_plus_original_manifest"]==total+r["manifest_bytes"],"object accounting")
    need(len(positions)==len(locate),"locations")
    return dict(receipt_sha256=PROOF,header_rehashes=len(sizes),container_bytes=sizes,total_bytes=total,
                payload_bytes=payload_bytes,overhead_bytes=header_bytes,earlier_records_rehashed=bool(transfer),
                source_npy_rehashed=(208 if onsite else 0),full_container_digests_recomputed=(12 if onsite else 0),
                observed_npy_roundtrip_matches=r["reverse_exact_files"],located=positions,
                model_execution=False,packaging_by_this_verifier=False)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--on-site",action="store_true")
    parser.add_argument("--transfer",type=Path)
    parser.add_argument("--comparison",type=Path)
    parser.add_argument("--locate",nargs="+",type=int,default=[])
    args=parser.parse_args()
    need(bool(args.transfer)==bool(args.comparison) and not (args.on_site and args.transfer),"paired prior records")
    print(enc(verify(args.on_site,args.transfer,args.comparison,args.locate)).decode())
