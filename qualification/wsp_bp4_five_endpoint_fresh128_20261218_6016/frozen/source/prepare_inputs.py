"""Copy and bind existing private inputs; no Actor, graph, optimizer or entropy."""
from pathlib import Path
import argparse,gzip,hashlib,json,os,stat,struct,time
OLD_PROTOCOL_SHA="4b375b2b4bcbb046b8b3e9407de9822dbc69f6c8b5e481115b72f1ffe3cf5cc6"
OLD_INPUT_SHA="9316e98e81af9076d308bf9b7a38f9ceb43b116fda8aa3629b1e050169893533"
HISTORY_SHA="0e68393c91278d7478fc3252f04bceba790b624c632baa431f7af1dccbcf61e9"
PRIOR_HISTORY_SHA="bcc0afab09b142642dda3e06bf5fbb7432a920f42ec6162e5fb0c91e3b9baa3a"
APPENDIX_SHA="5825ab6c033274173d51c505b97e5f54a47fb2dd55ae65aeb621b72bac0328fe"
BINARY_SHA="c115304bf7754981f669d6e3efa9f5f42eef7c37a8b6129bc767cd09b8b6eec1"
AUDIT_REVIEW_SHA="f0e4bd5dfbc9ca9d7cca1ff0c2f51b12ad798ad5592adf1ee8936114e9cb44d3"
ORIGINAL_PROFILE_SHA="91eb9712cadea126f5b9446a63fb9a7f1f3d0f60fc6af54e481ea151d0c0df3a"
MODEL_SOURCES={
 "parent":("prior","inputs/models/parent.safetensors","f4ffb8bb33d261299accdef21610ab4b09f7e090848664e719a0dc91cad83bfa"),
 "robust_f32":("prior","inputs/models/robust_f32.safetensors","4fb6dc02dfd1ed5f6c7622efbe61d0d7650dd195fa3d0a356a12c482eb14e429"),
 "matched_bp4_f32":("prior","inputs/models/matched_bp4_f32.safetensors","1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134"),
 "new_direct_f32":("audit","direct/imported_planning/CANDIDATE_FROZEN.safetensors","6c97919fcac25af82e61691c05e66ad2fa4dd101cedfcb6c63c0066a51ae9d95"),
 "new_autograd_f32":("audit","autograd2048/imported_planning/CANDIDATE_FROZEN.safetensors","6641175e1ba2f967709db2db7ca8f0c0ea79f994bbafc133ba20f93d4fc9fefe")}
TENSORS=(("w1",(48,85)),("b1",(48,)),("w2",(4,48)),("b2",(4,)))
LEDGER=[]
def need(ok,label):
    if not ok:raise ValueError(label)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def raw_read(root,rel,pin,role,expected_bytes=None):
    path=Path(rel);need(not path.is_absolute() and ".." not in path.parts,"relative read")
    p=root/path;need(p.is_file() and p.resolve().is_relative_to(root),"contained original")
    info=p.stat();raw=p.read_bytes();after=p.stat()
    need((info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),"stable source read")
    need(sha(raw)==pin and (expected_bytes is None or len(raw)==expected_bytes),"original byte identity "+str(p))
    LEDGER.append({"root":str(root),"path":str(path),"bytes":len(raw),"sha256":pin,"role":role})
    return raw
def write(out,rel,raw):
    p=out/rel;p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {"path":rel,"bytes":len(raw),"sha256":sha(raw)}
def obj(out,rel,value):
    return write(out,rel,(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
def no_duplicates(pairs):
    out={}
    for key,value in pairs:
        need(key not in out,"duplicate JSON field");out[key]=value
    return out
def inspect_f32(raw):
    need(len(raw)==17592,"complete frozen file extent")
    n=struct.unpack("<Q",raw[:8])[0]
    need(0<n<=4096 and 8+n<=len(raw),"safetensors header")
    header=json.loads(raw[8:8+n],object_pairs_hook=no_duplicates)
    need(set(header)=={"network."+k for k,_ in TENSORS},"four exact tensor names")
    offset=0;words=0
    for key,shape in TENSORS:
        count=1
        for x in shape:count*=x
        row=header["network."+key]
        need(set(row)=={"dtype","shape","data_offsets"} and row["dtype"]=="F32" and row["shape"]==list(shape)
             and row["data_offsets"]==[offset,offset+4*count],"complete contiguous F32 mapping")
        part=raw[8+n+offset:8+n+offset+4*count]
        need(len(part)==4*count,"complete tensor data")
        need(all((u[0]&0x7f800000)!=0x7f800000 for u in struct.iter_unpack("<I",part)),"all finite F32 words")
        offset+=4*count;words+=count
    need(8+n+offset==len(raw) and words==4324,"no trailing bytes/gaps")
    return {"tensors":4,"words":words,"finite":True,"storage":"F32","new_casts":0}
def strings(raw,count,label):
    rows=[json.loads(x) for x in raw.splitlines()]
    need(len(rows)==count and all(type(x) is str for x in rows) and len(set(rows))==count,label)
    return rows

def main(a):
    prior=Path(a.previous_root).resolve(strict=True);history_root=Path(a.history_root).resolve(strict=True)
    audit=Path(a.audit_root).resolve(strict=True);out=Path(a.output_root).resolve()
    need(out not in (prior,history_root,audit) and not any(out.is_relative_to(p) for p in (prior,history_root,audit)),'isolated preparation root')
    out.mkdir(parents=True,exist_ok=True)
    need(not (out/'inputs').exists() and not any((out/x).exists() for x in ('run','PROTOCOL_FROZEN.json','LAUNCH_INTENT.private.json','SCIENTIFIC_RUN_CLAIM.private.json')),'new input tree before science')
    obj(out,'INPUT_PREPARATION_INTENT.json',{'Actor':0,'worlds':0,'entropy':0,'status':'PREPARATION_ONLY','time_unix':time.time()})
    protocol=raw_read(prior,'PROTOCOL_FROZEN.json',OLD_PROTOCOL_SHA,'original completed challenge protocol')
    original=json.loads(protocol)
    old=raw_read(prior,'INPUT_MANIFEST.json',OLD_INPUT_SHA,'original complete input manifest')
    need(json.loads(protocol)['input_manifest_sha256']==OLD_INPUT_SHA,'original manifest binding')
    items=json.loads(old)['files'];index={x['path']:x for x in items};need(len(items)==len(index),'unique roles')
    prior_history=raw_read(prior,'inputs/known_signatures.jsonl',PRIOR_HISTORY_SHA,'prior complete3824',1543594)
    oldrows=strings(prior_history,3824,'complete previous exposure')
    appendix=raw_read(prior,'run/NEW_EXPOSURE_APPENDIX.private.json.gz',APPENDIX_SHA,'already exposed128 signatures',2982)
    exposed=[x['signature'] for x in json.loads(gzip.decompress(appendix))]
    need(len(exposed)==len(set(exposed))==128 and not set(exposed)&set(oldrows),'old128 unique and disjoint')
    history=raw_read(history_root,'NEXT_KNOWN3952.private.jsonl',HISTORY_SHA,'complete3952',1595276)
    history_rows=strings(history,3952,'complete3952 unique semantic strings')
    need(history_rows[:3824]==oldrows and set(history_rows)==set(oldrows)|set(exposed),'exact complete union')
    binary=b''.join(hashlib.sha256(x.encode()).digest() for x in history_rows)
    need(len(binary)==126464 and sha(binary)==BINARY_SHA and len({binary[i:i+32] for i in range(0,len(binary),32)})==3952,'full SHA bijection')
    records=[];copied=[]
    for item in items:
        rel=item['path']
        if not rel.startswith('inputs/') or rel.startswith('inputs/models/') or rel in ('inputs/known_signatures.jsonl','inputs/known_sha256.bin'):continue
        need(rel.startswith(('inputs/original_sources/','inputs/vendor/')) or rel=='inputs/parent_template.private.json.gz','unchanged dependency role')
        b=raw_read(prior,rel,item['sha256'],'unchanged source and physics',item['bytes'])
        records.append(write(out,rel,b));copied.append(rel)
    need(len(copied)==18,'complete original dependency closure')
    records.append(write(out,'inputs/known_signatures.jsonl',history));records.append(write(out,'inputs/known_sha256.bin',binary))
    review=raw_read(audit,'AUDIT_REVIEW_MANIFEST.json',AUDIT_REVIEW_SHA,'fixed five-arm new endpoint lineage',9666)
    review_index=json.loads(review)['files'];identities={}
    for name,(where,rel,pin) in MODEL_SOURCES.items():
        src=prior if where=='prior' else audit
        pn=index[rel] if where=='prior' else review_index[rel]
        need(pn['bytes']==17592 and pn['sha256']==pin,'candidate in prior frozen manifest')
        b=raw_read(src,rel,pin,'immutable full candidate',17592)
        ident=inspect_f32(b);records.append(write(out,'inputs/models/'+name+'.safetensors',b))
        identities[name]={'source_root':str(src),'source_path':rel,'bytes':len(b),'sha256':pin,**ident}
    need(len(records)==25,'25 complete scientific roles')
    profile=raw_read(prior,'NUMERIC_PROFILE_FROZEN.json',ORIGINAL_PROFILE_SHA,'required original numeric environment')
    write(out,'provenance/ORIGINAL_NUMERIC_PROFILE.json',profile)
    write(out,'provenance/ORIGINAL_CHALLENGE_PROTOCOL.json',protocol)
    write(out,'provenance/ORIGINAL_INPUT_MANIFEST.json',old)
    write(out,'provenance/NEW_ENDPOINT_AUDIT_REVIEW_MANIFEST.json',review)
    obj(out,'INPUT_PREPARATION.private.json',{'schema':'BP4-centered-five-arm-prospective128-input-preparation-v1','status':'PREPARED_NOT_EXECUTED',
        'files':records,'history_count':3952,'complete_history_sha256':HISTORY_SHA,'full_binary_SHA_mirror_bytes':len(binary),
        'exact_previous3824_plus_old128_union':True,'models':identities,'old_original_files_copied_unchanged':copied,
        'new_casts':0,'Actor':0,'graphs':0,'DP':0,'solver':0,'training':0,'entropy':0})
    obj(out,'INPUT_READ_LEDGER.private.json',{'reads':LEDGER,'new_science':False})
    print(json.dumps({'status':'PREPARED_NOT_EXECUTED','files':len(records),'bytes':sum(x['bytes'] for x in records),'history':3952,'models':5,'Actor':0,'entropy':0}))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for key in ('previous-root','history-root','audit-root','output-root'):ap.add_argument('--'+key,required=True)
    main(ap.parse_args())
