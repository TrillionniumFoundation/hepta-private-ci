"""Aggregate checks on Git objects only. Never unpack into files or import historical code."""
import argparse,base64,csv,hashlib,io,json,lzma,math,re,struct,tarfile,zipfile,zlib
from pathlib import Path,PurePosixPath
from collections import Counter
def check(ok,message="verification"):
    if not ok:raise ValueError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
CAP=96<<20
def decode(x):
    if x.startswith(b"\x1f\x8b"):
        d=zlib.decompressobj(31)
        out=d.decompress(x,CAP)
        check(d.eof and not d.unused_data and not d.unconsumed_tail)
        return out
    if x.startswith(b"\xfd7zXZ\0"):
        d=lzma.LZMADecompressor(memlimit=CAP)
        out=d.decompress(x,max_length=CAP)
        check(d.eof and not d.unused_data)
        return out
    raise ValueError("unknown frame")
def members(x):
    consumed=n=0
    seen=set()
    def take(name,size):
        nonlocal consumed,n
        n+=1
        consumed+=size
        check(0<=size<=CAP and consumed<=CAP and n<=12000)
        p=PurePosixPath(name)
        check(not p.is_absolute() and ".."not in p.parts and "\\" not in name and len(name)<4096 and name not in seen)
        seen.add(name)
    if x.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(x))as z:
            for row in z.infolist():
                if row.is_dir():continue
                take(row.filename,row.file_size)
                check(row.compress_type in (0,8) and not row.flag_bits & 1)
                with z.open(row) as f:y=f.read(row.file_size+1)
                check(len(y)==row.file_size and row.CRC==zlib.crc32(y))
                yield row.filename,y
    else:
        with tarfile.open(fileobj=io.BytesIO(x),mode="r:")as t:
            for row in t:
                if row.isdir():continue
                check(row.isfile()and not row.sparse)
                take(row.name,row.size)
                y=t.extractfile(row).read(row.size+1)
                check(len(y)==row.size)
                yield row.name,y
def content(root,ref):
    code,oid,n,digest=ref
    b=(root/oid).read_bytes()
    check(len(b)==n and sha(b)==digest and hashlib.sha1(("blob %d\0"%n).encode()+b).hexdigest()==oid,code)
    return b

REFS=[["D42916","f53d9eb1ca21bb355ec6084921398f4a7eb1cfa3",34960,"1a00a8aa7b4e3756811b18cf3fc9f60dbe2ef6c0e4e068184bc79a14a2d110a7"],["D3327","12d42d2a84366ff75b9153d9b3bacdc17f7a9acd",155310,"19b65df3ec3872ba35dc824cfb5e58dc5d6c3293cd57f200e566f6840bc1779a"],["D4238","182bb1d1065a539e7a5e281f95e2cc976157a707",6032,"3cde42e9d6f7ba25236ac591d98e8457e09ccdb8e544d1b9668d415bf97e2ba7"],["D14778","549756a12f8093a3479535b5110be0bfa59148fc",3901,"c545122ff19754fc93b66828bc52197190a9d2b0f1539ae826a36d076372475e"],["D12358","46b5f8f575ce334dba11543f684226d360ad5ff1",153921,"64207824fa011929013131271724dd585ec7942a6e5edbe3102789097d14f467"],["D17989","673d64eb6d0222f60a1371dc837cbd8fc6c7e528",1428,"af973af12072d3127fde5bf975c210cf114fa281e67a8d154c6e7b28886f75e8"],["D27272","9c00520629771f2bd0bf960ef19d05f2b962f716",34454,"5ef26eeb5474281e952ca83286ee27d1a5d751091343008593b5dfe561ec8500"],["D33478","bf95bf1d73c900016678ef4e8cc6c6d64822c385",11137,"7a828a9cdb1bd090ac7bfff7c1b908e7dbb653e402d5950cbf1b72b2efa382c0"],["D39582","e1d57458a479dc5d2b2113033899ff2a22e13161",2695,"ac313a84f42bb2c18f0685f14496abe1c081f37f966eb1953b757af6666b57be"],["D42962","f58d8c95fdc58febaad52ef3e04479806b8855f4",8628,"82fa6ef7caf0730bed106b5c4b5fff396d05c402d68ba6fc9448a7190472bc1c"],["D22672","81ce7a504c59fb1d36f090cde676c906b05a36b0",1048576,"0ae737b2ac95eb80ab29ba70e74ceaee400e47fa2ec86172e91fd05046850cdf"],["D4553","1a0930c1769047ac98266248a842693a45f7fd05",1048576,"3fcc729149d51f42bfb984f97e82f5aa313bb70965a9ca4797f4abb53226069f"],["D35569","cb47448ed5c33e255e70010bd5f8677a54ead8f8",1048576,"9f0a345fade505f9a002de339ac854470c566d46bed1d9e0c1e76dea468760f6"],["D35248","c97fa57239979fdc1b7b57a23133aa98556f83b6",1048576,"0d8d15862d4e250cfc7d7f6b11d36999c0c02060e2a69e98cdfcb1676c8fccd9"],["D20571","762af8fcd516d9c1c2bab7db720e363685507a3b",1048576,"8c51a11d454d2ca22913dc34c2c3370bcc18c9456f18feffd669c27f9b2b522d"],["D21558","7b9fb96d85f7b41f5f7fbcdb61c58248fb5b7c36",1048576,"cb712818d2d4f664d806ae7b3c457e743e064b798fe2e344c2967b08e524b682"],["D26592","9832c97f53c2f0f7e02e7ecc50cf747d5d837d98",1048576,"43d6a3030a304e7d894a1668f735bd1cf5241d45fd791bc684d05e38844372ef"],["D3970","1682f76b44d2c1e69d238afa46589a074961de2a",1048576,"5c7f6261803a77215327d9ca4646c22ec7adec2baba1cd0e6e8b2c0116e36dd2"],["D33810","c17d38acecf40f7311c721aa1433052582fb3507",1048576,"101c275b8c2a666152780cab3617f1984591dc6850608973bf34bb6bc3145bc9"],["D18214","688f0324d44cebbf8466bfbebf13e631bc64f26a",1048576,"1f9b4bff6174ccab1f63669118f11bdd217ed36e2c842c2994156426d9646504"],["D41665","edff65974852b25e92c45f5b8c5b37325b8c08fa",1048576,"9ceddba050949e85ee787d298e491213fc93554359bacc303e6a50425761011a"],["D33933","c22abe1d4a3fd10f7877fc3c4b987aa57f96d37a",1048576,"9ee801a4029bc7b5f7772465e8956befbe6d0146644f799839d3e6f96c0098c6"],["D39037","dee8112be4f6817ecdde4b08c7f0250f04a1dd2a",1048576,"c35e2f944375c16a65bd842000506fb2098a1b4a52440eeffa93a29a48469a8d"],["D18901","6c42e6bb81650558f3245386a720abb03396d9a8",1048576,"7bd00cab772edfc7e5e1043fbe5977d3a32a8c7f49d68f0800c1bd30ea3fcbe3"],["D25099","8f8ccac437e2d4fd75c347289ba0ef8ebdb20224",877792,"49ca6e645d4ba68cc442a935b1e2c7e033b82b3bb9e69d4bb4dde2faf57bc600"],["D4306","188bb065ad088c41169a2ed69827a3a7b7577e25",11164,"f87e8f8531483313013d64a413b207c26ab14c09f82500088b506b5a682bc794"],["D43440","f86b610d4424af014dc0a1c7b251d9d31ef2dfb0",103834,"5d27742563e7fbf44f49642e21231b24416770489c3f22bbd30a8111ed64e3b0"],["D18434","69dc54936cebbe8b80012ed47efd3da84c1ca9c6",101154,"34a784a3d04e0c230e3ca260b69a3d029f3bd3d24e1bc77e08fad7f396913e1f"],["D31756","b581bb9f2e0eb66d9fcca907b0a9481927f19ef4",2372,"61667dbcc66f4b64cbd3c7b3009cc08f2cb9c8880152e9ef12b05d49a269e738"],["D15975","5bcfd60f33aa7b1d023fe7e64ab5cd57b5a1440c",319285,"9eee62da9680390d3fb028e8afa85b8c660972b4c94324615cd485a12a973e7a"],["D5697","2049c336b42bb4c4c76cdcb4e31466f7a34fc61f",229088,"d8acee63df201e92791e02e0e7d2cb2cbd6fba981c3166d1c569408363e53729"],["D44357","fdaa4b1546dd646e3e78cb6faa0cdc0284294efb",22358,"9d98affd2e8e0394f6dc5ef0316ecc30dcc59b91c7c0661d5daf9cf42db4579b"]]
COUNT=25
def canonical(x):
    return json.dumps(x,separators=(",",":"),sort_keys=True,allow_nan=False).encode()
def unique(pairs):
    out={}
    for k,v in pairs:
        check(k not in out,"duplicate")
        out[k]=v
    return out
def parse(s):
    return json.loads(s,object_pairs_hook=unique,parse_constant=lambda v:check(False,"nonfinite"))
def roll(previous,ordered):
    check(ordered==sorted(set(ordered))and len(ordered)==44762)
    def pair(mask):
        old=[x for k,x in enumerate(ordered)if not (mask>>k&1)]
        rem=[x for k,x in enumerate(ordered)if (mask>>k&1)]
        return dict(covered=len(old),remaining=len(rem),covered_ids_sha256=sha(canonical(old)),
                    remaining_ids_sha256=sha(canonical(rem)),remaining_zero_based_ledger_hex=format(mask,"x"))
    bits=int(previous["remaining_zero_based_ledger_hex"],16)
    check(bits.bit_length()<=len(ordered) and previous["covered"]==42277)
    check(all(previous[k]==v for k,v in pair(bits).items()),"old mask")
    for i,(_,oid,_,_) in enumerate(REFS):
        at=ordered.index(oid)
        check((bits>>at&1)==int(i<COUNT),"duplicate")
        bits&=~(1<<at)
    return dict(prior=previous["covered"],added=COUNT,**pair(bits))




PINS={
"results/rebind/history_rebind.json":"ba87feffdf508aa23fb066db67d252876ffd0592d48b49b227ab768d40925f9d",
"results/avjoint/av_joint_score.py":"2538a3658d3956a857f269912f95b5c95efdaf681bdb73ef35bfb96d8bef9562",
"phone_data.py":"3a9f4d03d8151b2ae3d52052a1a3352c761f48edae7eba3dc0a81fdc8d1a4438",
"audio60_transfer.py":"3351f6c29683ec8c12408a9d6b03e001849b4aee30301edefba8626f2900a729"}
RANK="eb77f482b5d34b1e5ce12ff938ff3cb3a2bd7fc0cba08da19bf4b565d0867daf"
FULL="5d77d682d6f3f943902dc7bdf238676529a9123cb704837dc59e41d031c8cae4"
def restore(u,src):
    z=parse(src["results/rebind/history_rebind.json"])
    check((z["reused_tips"],z["direct_tips"],z["tips"])==(239,19,258))
    check(z["all_pairs_without_main"]==46714 and z["unique_without_main"]==44762)
    by_blob=None
    if u.aliases:
        by_blob=parse(u.aliases.read_bytes())
        check(sha(canonical(by_blob))==FULL)
        check(sum(len(v)for v in by_blob.values())==46714 and len(by_blob)==44762)
        check(sum(n for v in by_blob.values()for t,n in v.values())==2190305)
        primary=[[k,min(paths),paths[min(paths)][0]]for k,paths in sorted(by_blob.items())]
        check(sha(canonical(primary))==RANK)
    if u.ledger:
        raw=u.ledger.read_bytes()
        check(len(raw)==z["ledger_size"]and sha(raw)==z["ledger_sha256"])
        primary=[[b,p,t]for b,c,g,i,s,p,t in map(parse,raw.splitlines())]
        check(sha(canonical(primary))==RANK)
    check(u.aliases or u.ledger)
    return [k for k,p,t in primary],dict(primary_oid_path_tip_sha256=RANK,
        optional_complete_map_sha256=FULL,old_tips=239,additional_tips=19,
        distinct_path_pairs=46714,objects=44762,prior_ledger_sha256=z["ledger_sha256"])

def archives(d,src):
    m=parse(d[43440])
    q=parse(d[18434])
    check(len(m["parts"])==15)
    pieces=[]
    for field,item in zip(REFS[10:25],m["parts"],strict=True):
        key,oid,size,digest=field
        check((item["git_blob_sha1"],item["bytes"],item["sha256"])==(oid,size,digest))
        pieces.append(d[int(key[1:])])
    raw=b"".join(pieces)
    check(sha(raw)==m["archive_sha256"]and len(raw)==m["compressed_bytes"])
    files=list(members(decode(raw)))
    check(len(files)==len(m["members"])==605)
    def entries(data):
        return Counter((a["bytes"],a["sha256"])for a in data)
    actual=Counter((len(b),sha(b))for k,b in files)
    check(actual==entries(m["members"]))
    paths={sha(b):p for p,b in files}
    check(len(paths)==605 and all(paths[v["sha256"]]==v["path"]for v in m["members"]+q["files"]))
    check(sum(len(b)for k,b in files)==m["uncompressed_file_bytes"])
    check(len(q["files"])==604 and q["audio_feature_cache"]["rows"]==600)
    cache=q["audio_feature_cache"]["sha256"]
    check(cache in (h for n,h in actual))
    check(entries(q["files"])==Counter({(n,h):cnt for (n,h),cnt in actual.items()if h!=cache}))
    check(sha(json.dumps(q["files"],sort_keys=True).encode())==q["sha256"])
    check(b"source_identity = hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()" in d[4306])
    fmt={}
    for p,b in files:
        name=PurePosixPath(p).name
        if name.endswith(".gz"):
            z=decode(b)
            magic,count=struct.unpack(">II",z[:8])
            check(magic in (2049,2051) and count in (10000,60000))
            if magic==2051:check(z[8:16]==struct.pack(">II",28,28) and len(z)==16+count*784)
            else:check(len(z)==8+count)
            fmt[(magic,count)]=sha(z)
    check(len(fmt)==4)
    import wave
    wavs=0
    pcm=set()
    for p,b in files:
        if p.endswith(".wav"):
            with wave.open(io.BytesIO(b),"rb")as f:
                check((f.getsampwidth(),f.getframerate(),f.getnchannels())==(2,8000,1))
                check(f.getnframes()>0 and f.getcomptype()=="NONE")
                samples=f.readframes(f.getnframes())
                check(len(samples)==2*f.getnframes())
                pcm.add(sha(samples))
                wavs+=1
    check(len(pcm)==wavs==600)
    import numpy.lib.format as fmt_npy
    npz=next(b for p,b in files if sha(b)==cache)
    headers=0
    for p,b in members(npz):
        f=io.BytesIO(b)
        check(fmt_npy.read_magic(f)==(1,0))
        shape,order,dtype=fmt_npy.read_array_header_1_0(f,max_header_size=4096)
        check(shape[0]==600 and not dtype.hasobject and len(b)-f.tell()==math.prod(shape)*dtype.itemsize)
        headers+=1
    check(headers==5)
    photo="0402a96d92fd2663957122ceb108a494c5af83dab82d92729df917d7dec38c34"
    speech="beaca4fb849cad13103b2cffba913b3d7fdb5f15222da4ddd07187b3c38a757a"
    v=src["results/avjoint/av_joint_score.py"].decode()
    check(("LABELS='"+photo+"'")in v and ("ARCHIVE='"+speech+"'")in v and "len(b)==10008"in v)
    check(fmt[(2049,10000)]!=photo)
    old=src["phone_data.py"].decode()
    check(("COMMIT='"+q["fsdd_commit"]+"'")in old and "len(keys)==384"in old)
    check("len(earlier)==3000"in src["audio60_transfer.py"].decode())
    return dict(compressed_bytes=len(raw),archive_sha256=sha(raw),members=len(files),
        member_bytes=sum(len(b)for k,b in files),matched_source_items=len(q["files"]),
        manifest_id=q["sha256"],wave_headers=wavs,distinct_pcm=len(pcm),features_sha256=cache,
        idx_test_labels_sha256=fmt[(2049,10000)],prior_test_labels_sha256=photo,
        same_image_test_labels=False,shares_audio_publisher_commit=True,
        same_pcm_set=False,pcm_intersection_not_measured=True,prior_full_pcm_count=3000,prior_subset_count=384)

def split_checks(d):
    source=parse(d[18434])["sha256"]
    speech,pictures,fresh=(parse(d[j])for j in (15975,5697,44357))
    check(speech["source_manifest_sha256"]==pictures["source_manifest_sha256"]==source)
    def grouped(v,key,field):
        groups=[]
        for part in ("train","val","test"):
            y=v["splits"][part]
            check(len(y[key])==y["episodes"])
            g=set(y[key])
            if field:check(len(g)==y[field])
            groups.append(g)
        check(len(set.union(*groups))==sum(map(len,groups)))
        return groups
    a=grouped(speech,"audio_source_ids","unique_recordings")
    b=grouped(pictures,"image_source_ids","unique_images")
    s=grouped(speech,"speakers",None)
    other=set(fresh["splits"]["test"]["image_source_ids"])
    check(len(other)==128 and not other.intersection(set.union(*b)))
    return dict(unique_audio=list(map(len,a)),unique_images=list(map(len,b)),speaker_counts=list(map(len,s)),
        reported_fresh_image_ids=128,overlap_in_reported_ids=0)

def other(d):
    x=parse(decode(d[42916]))
    def flat(z):
        if type(z)is list:
            for q in z:yield from flat(q)
        else:
            check(type(z)in (int,float)and math.isfinite(z))
            yield z
    count=0
    max_delta=0.
    for k,z in x["parameters"].items():
        p,q=[list(flat(z[n]))for n in ("initial","final")]
        check(len(p)==len(q))
        count+=len(p)
        max_delta=max(max_delta,abs(math.dist(p,q)-x["parameter_update_norms"][k]))
    check(count==x["parameter_count"]==28 and max_delta<1e-6)
    check(len(x["history"])==80 and all(r["step"]==i and len(list(flat(list(r["gradients"].values()))))==28
        for i,r in enumerate(x["history"])))
    check(x["initial_loss"]>x["final_loss"] and x["smoke_passed"])
    z=parse(decode(d[3327]))
    keys={(r["seed"],r["session_id"],r["policy"])for r in z}
    check(len(keys)==len(z)==3200 and len(set((i,j)for i,j,k in keys))==640)
    check(len(set(k for i,j,k in keys))==5 and all(r["sampled_path_equal"] and r["action_mismatches"]==0 for r in z))
    check(max(r["maximum_q_error"]for r in z)<1e-14)
    old=math.fsum(r["legacy_cpu_seconds"]for r in z)
    new=math.fsum(r["incremental_cpu_seconds"]for r in z)
    for j in (4238,14778,12358,17989,31756):
        check(isinstance(parse(decode(d[j])if j==17989 else d[j]),dict))
    for j in (33478,39582,42962):check(len(d[j].decode())>0)
    manifest=parse(d[12358])
    check(len(manifest["members"])==747 and all(re.fullmatch("[a-f0-9]{64}",r["sha256"])for r in manifest["members"]))
    container=list(members(d[27272]))
    return dict(historical_smoke_parameters=count,steps=80,max_parameter_update_norm_error=max_delta,
                initial_loss=x["initial_loss"],final_loss=x["final_loss"],
                replay_rows=len(z),replay_sessions=640,policies=5,decisions=sum(r["decisions"]for r in z),
                max_q_error=max(r["maximum_q_error"]for r in z),action_mismatches=0,archived_cpu_legacy=old,
                archived_cpu_incremental=new,manifest_items=747,zip_members=len(container))

def run():
    a=argparse.ArgumentParser()
    for k in ("data","release","previous"):a.add_argument(k,type=Path)
    for k in ("ledger","aliases"):a.add_argument("--"+k,type=Path)
    u=a.parse_args()
    src={p:(u.release/p).read_bytes()for p in PINS}
    check(all(sha(src[p])==digest for p,digest in PINS.items()))
    ids,alias=restore(u,src)
    state=roll(parse(u.previous.read_bytes()),ids)
    d={int(k[0][1:]):content(u.data,k)for k in REFS}
    state.update(refs=REFS,source_pins=PINS,bytes_new=sum(v[2]for v in REFS[:COUNT]),mapping=alias,
                 origin=archives(d,src),split=split_checks(d),additional=other(d))
    print(canonical(state).decode())
if __name__=="__main__":run()
