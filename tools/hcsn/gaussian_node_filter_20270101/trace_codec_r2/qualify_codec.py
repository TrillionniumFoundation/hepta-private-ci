"""Bounded codec-only qualification. No scientific algorithm is imported."""
import argparse, hashlib, importlib.util, io, json, os, random, resource, signal, struct, sys, time, traceback, zipfile
from pathlib import Path
START=time.monotonic()
CHECKS=[]
def need(ok,label):
    if not ok: raise AssertionError(label)
def check(label,ok):
    need(ok,label); CHECKS.append({"label":label,"passed":True})
def ident(raw): return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def encoded(x): return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def save(p,raw):
    with p.open("xb") as f: f.write(raw); f.flush(); os.fsync(f.fileno())
    p.chmod(0o600)
def guard(): need(time.monotonic()-START<60,"codec wall budget")
def load(name,path):
    need(name not in sys.modules,"fresh codec module")
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec); sys.modules[name]=module
    spec.loader.exec_module(module); return module
def main():
    parser=argparse.ArgumentParser()
    for name in ("protocol","input","output"): parser.add_argument("--"+name,type=Path,required=True)
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU,(55,60))
    resource.setrlimit(resource.RLIMIT_AS,(512*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE,(32*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def alarm(_n,_f): raise TimeoutError("codec qualification alarm")
    signal.signal(signal.SIGALRM,alarm); signal.signal(signal.SIGXCPU,alarm)
    signal.setitimer(signal.ITIMER_REAL,60)
    output=args.output.resolve(); output.mkdir(mode=0o700)
    try:
        protocol=json.loads(args.protocol.read_bytes()); root=Path(__file__).resolve().parent
        before={}
        for name,expected in protocol["sources"].items():
            path=root/name
            need(path.is_file() and not path.is_symlink(),"ordinary source")
            need(ident(path.read_bytes())==expected,"frozen source identity"); before[name]=expected
        original=args.input.read_bytes()
        need(ident(original)==protocol["actual_input"],"frozen original input")
        lines=original.splitlines(keepends=True)
        need(len(lines)==99 and all(x.endswith(b"\n") for x in lines),"99 complete original lines")
        c=load("trace_binary_codec",root/"trace_binary_codec.py")
        b=load("trace_json_bridge",root/"trace_json_bridge.py")
        def reject(label,fn,needle=None):
            try: fn()
            except c.CodecError as e:
                need(needle is None or needle in str(e),label+" wrong refusal"); check(label,True)
            else: raise AssertionError(label+" was accepted")
        frames=[]
        for i,raw in enumerate(lines):
            f=b.frame_from_original_json(raw,i); restored=c.decode_frame(c.encode_frame(f))
            check("original_line_"+str(i),restored==f and b.original_json_from_frame(restored,i)==raw)
            frames.append(f)
        # Original per-step order alternates; initialization is Gaussian/direct.
        # Cross-flow headers below are codec fixtures, not new model states.
        reject("original_t1_direct_wrong_order",lambda:b.frame_from_original_json(lines[2],3),"stream order")
        reject("original_t1_gaussian_wrong_order",lambda:b.frame_from_original_json(lines[3],2),"stream order")
        cross_initial=json.loads(lines[0]); cross_initial["flow"].update(index=1,first=1)
        cross_initial=b.canonical(cross_initial)
        cross_frame=b.frame_from_original_json(cross_initial,130)
        check("flow1_initial_gaussian_position",b.original_json_from_frame(cross_frame,130)==cross_initial)
        reject("flow1_initial_wrong_flow_position",lambda:b.frame_from_original_json(cross_initial,0),"stream order")
        cross_direct=json.loads(lines[2]); cross_direct["flow"].update(index=1,first=1)
        cross_direct=b.canonical(cross_direct)
        cross_frame=b.frame_from_original_json(cross_direct,133)
        check("flow1_t1_direct_position",b.original_json_from_frame(cross_frame,133)==cross_direct)
        reject("flow1_t1_direct_wrong_order",lambda:b.frame_from_original_json(cross_direct,132),"stream order")
        prefix=c.encode_trace(tuple(frames))
        check("original_prefix_stream",tuple(c.iter_trace(prefix))==tuple(frames))
        save(output/"ORIGINAL_99_RECORDS.f64b",prefix)
        special=(0,1<<63,0x7ff0000000000000,0xfff0000000000000,0x7ff8000000000001,
                 0x7ff8000000001234,0x7ff0000000000001,0xffffffffffffffff,1,
                 (1<<52)-1,1<<52,0x7fefffffffffffff,0x3ff0000000000000)
        rng=random.Random(202701010641); synthetic=[]
        for n in (1,2,3,7,8,9,63,64,65,2178,8320):
            patterns=((0,)*n,tuple(special[i%len(special)] for i in range(n)),
                      tuple(0 if i%3==0 else rng.getrandbits(64) for i in range(n)))
            for sparse in (False,True):
                for p,words in enumerate(patterns):
                    f=c.Frame(words,b"opaque-codec-only-metadata",sparse); raw=c.encode_frame(f)
                    d=c.decode_frame(raw)
                    check("synthetic_"+str((n,sparse,p)),d==f and c.encode_frame(d)==raw)
                    synthetic.append(f)
        check("synthetic_66",len(synthetic)==66)
        syn=c.encode_trace(tuple(synthetic))
        check("synthetic_stream",tuple(c.iter_trace(syn))==tuple(synthetic))
        save(output/"SYNTHETIC_SPECIAL_WORDS.f64b",syn)
        seed=c.encode_frame(c.Frame(special,b"x",True))
        need(len(seed)==155,"fixed refusal seed length")
        for cut in range(len(seed)): reject("frame_truncation_"+str(cut),lambda cut=cut:c.decode_frame(seed[:cut]))
        reject("frame_trailing",lambda:c.decode_frame(seed+b"x"))
        for off in (0,5,12,24,len(seed)-33,len(seed)-1):
            changed=seed[:off]+bytes([seed[off]^1])+seed[off+1:]
            reject("frame_changed_"+str(off),lambda changed=changed:c.decode_frame(changed))
        def forged(fields,payload):
            header=c.FRAME_HEADER.pack(*fields)
            return header+payload+hashlib.sha256(header+payload).digest()
        fields=[c.FRAME_MAGIC,1,1,0,1,1,0,1]; payload=b"\x01"+struct.pack("<Q",1)
        for label,index,value in (("magic",0,b"BAD!"),("version",1,2),("encoding",2,2),
            ("reserved",3,1),("zero_slots",4,0),("too_many_slots",4,8321),
            ("stored_count",5,2),("metadata_cap",6,2017),("mask_length",7,2)):
            x=list(fields); x[index]=value; raw=forged(x,payload)
            reject("forged_"+label,lambda raw=raw:c.decode_frame(raw))
        reject("stored_plus_zero",lambda:c.decode_frame(forged(fields,b"\x01"+b"\0"*8)),"positive zero")
        reject("unused_mask_bit",lambda:c.decode_frame(forged(fields,b"\x81"+struct.pack("<Q",1))),"unused mask")
        reject("mask_population",lambda:c.decode_frame(forged(fields,b"\0"+struct.pack("<Q",1))),"population")
        cuts=sorted(set(range(76))|{len(syn)//2,len(syn)-52,len(syn)-1})
        need(len(cuts)==79,"fixed stream refusal cuts")
        for cut in cuts: reject("stream_truncation_"+str(cut),lambda cut=cut:tuple(c.iter_trace(syn[:cut])))
        reject("stream_trailing",lambda:tuple(c.iter_trace(syn+b"x")))
        def resign(header):
            body=header+syn[c.HEADER.size:-c.FOOTER.size]
            done,count,size,_=c.FOOTER.unpack(syn[-c.FOOTER.size:])
            return body+c.FOOTER.pack(done,count,size,hashlib.sha256(body).digest())
        magic,version,count,slots=c.HEADER.unpack_from(syn)
        reject("declared_slots",lambda:tuple(c.iter_trace(resign(c.HEADER.pack(magic,version,count,slots-1)))))
        reject("declared_frames",lambda:tuple(c.iter_trace(resign(c.HEADER.pack(magic,version,count+1,slots)))))
        writer=c.TraceWriter(io.BytesIO(),1,1)
        reject("missing_frame_footer",writer.finish)
        writer.append(c.Frame((0,),b"",True))
        reject("extra_frame",lambda:writer.append(c.Frame((0,),b"",True)))
        writer.finish(); reject("second_footer",writer.finish)
        reject("metadata_overflow",lambda:c.encode_frame(c.Frame((0,),b"x"*2017,False)))
        class Sink:
            def __init__(self): self.bytes=0
            def write(self,raw): self.bytes+=len(raw); return len(raw)
        def overflow():
            sink=Sink(); w=c.TraceWriter(sink,1560,3895344)
            f=c.Frame((1,)*8320,b"M"*2016,False)
            for _ in range(1560): w.append(f)
        reject("trace_output_budget",overflow,"trace byte cap")
        reject("bool_declared_frame_count",lambda:c.TraceWriter(io.BytesIO(),True,0),"frame count")
        reject("declared_frame_overflow",lambda:c.TraceWriter(io.BytesIO(),1561,0),"frame count")
        reject("declared_slot_overflow",lambda:c.TraceWriter(io.BytesIO(),0,3895345),"total slots")
        for name,change in (("extra_key",lambda x:x.update(extra=1)),
            ("bad_slot_count",lambda x:x.update(state_entries=0)),
            ("nan_word",lambda x:x["masses_hex"].__setitem__(0,"nan")),
            ("inf_word",lambda x:x["masses_hex"].__setitem__(0,"inf")),
            ("wrong_ordinal",lambda x:x.update(cursor=1))):
            changed=json.loads(lines[0]); change(changed)
            reject("original_bridge_"+name,lambda changed=changed:b.frame_from_original_json(b.canonical(changed),0))
        reject("duplicate_json_key",lambda:b.frame_from_original_json(lines[0].replace(b'{"algorithm":',b'{"cursor":0,"algorithm":',1),0))
        reject("nonfinite_json_constant",lambda:b.frame_from_original_json(lines[0].replace(b'"cursor":0',b'"cursor":NaN',1),0))
        direct=json.loads(lines[1])
        direct.update(cursor=1,state_entries=4,masses_hex=["0x1.0000000000000p+0"]*3+["0x0.0p+0"])
        reject("fixed_support_overflow",lambda:b.frame_from_original_json(b.canonical(direct),2),"support")
        direct["masses_hex"]=["-0x0.0p+0","0x1.0000000000000p+0","0x0.0p+0","0x0.0p+0"]
        f=b.frame_from_original_json(b.canonical(direct),2)
        check("negative_zero_preserved",f.words[0]==1<<63 and b.original_json_from_frame(c.decode_frame(c.encode_frame(f)),2)==b.canonical(direct))
        bound=c.fixed_panel_bound()
        check("exact_capacity_formula",bound==protocol["capacity_bound"])
        path=output/"SYNTHETIC_CAPACITY_BOUND.f64b"
        with path.open("xb") as stream:
            writer=c.TraceWriter(stream,1560,3895344)
            for _flow in range(12):
                for t in range(65):
                    guard()
                    writer.append(c.Frame((0x3ff0000000000000,)*2178,b"M"*2016,False))
                    n=2 if t==0 else 2*t*(t+1)
                    supported=2 if t==0 else t*(t-1)+2
                    writer.append(c.Frame((0x7ff8000000000001,)*supported+(0,)*(n-supported),b"M"*2016,True))
            written=writer.finish(); stream.flush(); os.fsync(stream.fileno())
        path.chmod(0o600)
        check("actual_capacity_bytes",written==path.stat().st_size==25496920<c.TRACE_CAP)
        raw_capacity=path.read_bytes(); decoded_count=0
        for ordinal,f in enumerate(c.iter_trace(raw_capacity)):
            t=(ordinal//2)%65
            n=2178 if ordinal%2==0 else (2 if t==0 else 2*t*(t+1))
            supported=n if ordinal%2==0 else (2 if t==0 else t*(t-1)+2)
            word=0x3ff0000000000000 if ordinal%2==0 else 0x7ff8000000000001
            need(f.words==(word,)*supported+(0,)*(n-supported) and f.metadata==b"M"*2016,
                 "synthetic capacity frame exact bits")
            decoded_count+=1
        check("capacity_1560_frames",decoded_count==1560); del raw_capacity
        need(len(CHECKS)==protocol["expected_checks"]==450,"fixed codec panel complete")
        need(all(ident((root/n).read_bytes())==v for n,v in before.items()),"sources after")
        need(ident(args.input.read_bytes())==protocol["actual_input"],"input after")
        guard()
        result={"schema":"hepta.gaussian-node.trace-codec.qualification.r2","accepted":True,
            "original_scientific_accepted":False,"scientific_imports":0,"scientific_calls":0,
            "new_random_scientific_samples":0,"original_complete_records":99,
            "original_partial_footer_used":False,"synthetic_frame_cases":66,
            "synthetic_capacity_frames":decoded_count,"checks":CHECKS,"check_count":len(CHECKS),
            "capacity_bound":bound,"sources_before_after_equal":before,
            "original_input_before_after_equal":protocol["actual_input"],"python":sys.version,
            "elapsed_before_result":time.monotonic()-START,
            "scope":"Lossless codec and refusal only. Synthetic words are not probability states. The original scientific panel remains failed."}
        save(output/"RESULT.json",encoded(result))
        files=sorted(p for p in output.iterdir() if p.is_file())
        rows=[dict(path=p.name,**ident(p.read_bytes())) for p in files]
        save(output/"MANIFEST.json",encoded({"files":rows}))
        archive=output/"CODEC_RAW.zip"
        with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for p in files+[output/"MANIFEST.json"]: z.write(p,p.name)
        need(archive.stat().st_size<=8*1024**2,"codec archive cap")
        with zipfile.ZipFile(archive) as z:
            need(z.testzip() is None,"archive CRC")
            for row in rows: need(ident(z.read(row["path"]))=={k:row[k] for k in ("bytes","sha256")},"archive exact members")
        with archive.open("rb") as f: os.fsync(f.fileno())
        save(output/"CLOSED.json",encoded({"accepted":True,"archive":ident(archive.read_bytes()),"requires_outer_exit_zero":True}))
        need(sum(p.stat().st_size for p in output.iterdir() if p.is_file())<=64*1024**2,"aggregate codec output cap")
        fd=os.open(output,os.O_RDONLY|os.O_DIRECTORY); os.fsync(fd); os.close(fd)
        guard()
        print(json.dumps({"accepted":True,"checks":len(CHECKS),"original_records":99,
            "scientific_calls":0,"archive":ident(archive.read_bytes())},sort_keys=True),flush=True)
        guard(); signal.setitimer(signal.ITIMER_REAL,0); return 0
    except BaseException:
        signal.setitimer(signal.ITIMER_REAL,0)
        failure={"accepted":False,"traceback":traceback.format_exc(),"completed_checks":CHECKS,
            "scientific_calls":0,"elapsed_seconds":time.monotonic()-START,"no_retry":True}
        try: save(output/"FAILURE.json",encoded(failure))
        finally: print(json.dumps({"accepted":False,"failure":failure["traceback"]}),flush=True)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
