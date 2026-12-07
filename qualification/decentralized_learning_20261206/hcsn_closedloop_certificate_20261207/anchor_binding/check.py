"""Bind captured FP32 parameter/input anchors to frozen original NPZ bytes.

Standard library only. Parse NPY headers/raw words directly; decode binary64 as
Fraction and round to binary32 by exact nearest/ties-even integer arithmetic.
No NumPy, no model import, no forward, no fitting, no target member is decoded.
"""
import ast,hashlib,json,pathlib,struct,sys,time,zipfile
from fractions import Fraction as F
ROOT=pathlib.Path(__file__).resolve().parents[1]
EXPECTED={
"INPUT_MANIFEST.json":"be0f310e09a4e0b6056870dacfb83425162cef8830e1d62f082fe3f78660d99b",
"CLOSEDLOOP_PROTOCOL.json":"95d932d0f684718705ca74d831f4536d61edf01e9044ce5c638ec2da09eecf04",
"closedloop-capture-source01/capture.py":"7b4875fdacb7c5271a037ebd24c62573eb9af21a96f6f8576f17a6614066d14b",
"closedloop-capture01/CAPTURE_RESULT.json":"747740bda2a0640c96d708fabb901215c79ec00091ed7eb9d6982d4a18c27fc5",
"closedloop-capture01/python_frames.jsonl":"34277247af37732fdcf637e6671d46c9be00e0692918cdfdc579176d46353230",
"native-attempt01/native_frames.jsonl":"ae97efda5ef180e907ea7d376d7b15331f8bdba3ebb5e12c1fce1f5e54d34b0c",
"closedloop-attempt01/CERTIFICATE_RESULT.json":"cb1f0daf7297af38ac2d239f4a427a110fee9a1b1015f1cb1e2d68c22460c0d9"}
def sha(data):return hashlib.sha256(data).hexdigest()
def nearest(n,d):
    q,r=divmod(n,d)
    return q+int(2*r>d or (2*r==d and q%2==1))
def rn32_from_64(word):
    sign=word>>63;e=(word>>52)&2047;m=word&((1<<52)-1)
    assert e!=2047,"nonfinite source"
    if m==0 and e==0:return sign<<31
    if e:m+=1<<52
    power=-1074 if e==0 else e-1075
    x=F(m*(1<<power),1) if power>=0 else F(m,1<<(-power))
    n,d=x.numerator,x.denominator
    exponent=n.bit_length()-d.bit_length()
    if exponent>=0:
        if n<d*(1<<exponent):exponent-=1
    elif n*(1<<(-exponent))<d:exponent-=1
    if exponent < -126:
        mantissa=nearest(n*(1<<149),d)
        assert 0<=mantissa<=1<<23
        result=mantissa
    else:
        shift=23-exponent
        mantissa=nearest(n*(1<<shift),d) if shift>=0 else nearest(n,d*(1<<(-shift)))
        assert (1<<23)<=mantissa<=(1<<24)
        if mantissa==1<<24:mantissa>>=1;exponent+=1
        assert exponent<=127,"source overflows binary32"
        result=((exponent+127)<<23)|(mantissa-(1<<23))
    return (sign<<31)|result

def check_rounding():
    cases=[(0x0000000000000000,0x00000000),(0x8000000000000000,0x80000000),
           (0x3ff0000000000000,0x3f800000),(0x3810000000000000,0x00800000),
           (0x36a0000000000000,0x00000001),(0x3690000000000000,0x00000000),
           (0xb690000000000000,0x80000000),(0x36a8000000000000,0x00000002),
           (0x3ff0000010000000,0x3f800000),(0x3ff0000030000000,0x3f800002),
           (0x47efffffe0000000,0x7f7fffff)]
    for source,target in cases:assert rn32_from_64(source)==target,(hex(source),hex(target))
    return len(cases)

def read_npy(raw):
    assert raw[:6]==b"\x93NUMPY"
    version=tuple(raw[6:8])
    assert version in [(1,0),(2,0),(3,0)]
    width=2 if version==(1,0) else 4
    size=int.from_bytes(raw[8:8+width],"little")
    start=8+width+size
    header=ast.literal_eval(raw[8+width:start].decode("utf-8" if version==(3,0) else "latin1").strip())
    assert set(header)=={"descr","fortran_order","shape"}
    descr=header["descr"];shape=header["shape"]
    assert descr in ("<f4","<f8",">f4",">f8")
    assert isinstance(shape,tuple) and all(type(d) is int and d>=0 for d in shape)
    count=1
    for d in shape:count*=d
    size=int(descr[-1]);assert len(raw)-start==count*size
    words=list(struct.unpack(descr[0]+("I" if size==4 else "Q")*count,raw[start:]))
    if header["fortran_order"] and len(shape)>1:
        ordered=[]
        for linear in range(count):
            indices=[];left=linear
            for extent in reversed(shape):indices.append(left%extent);left//=extent
            indices.reverse();offset=0;stride=1
            for index,extent in zip(indices,shape):offset+=index*stride;stride*=extent
            ordered.append(words[offset])
        words=ordered
    convert=(lambda w:w) if size==4 else rn32_from_64
    bits=[convert(w) for w in words]
    assert all((w>>23)&255!=255 for w in bits)
    return list(shape),bits,{"descr":descr,"fortran_order":header["fortran_order"],"npy_version":list(version),"raw_member_sha256":sha(raw),"raw_member_bytes":len(raw)}

def main():
    assert len(sys.argv)==2
    out=pathlib.Path(sys.argv[1]);out.mkdir(exist_ok=False)
    start=time.perf_counter_ns()
    for path,digest in EXPECTED.items():assert sha((ROOT/path).read_bytes())==digest,path
    manifest=json.loads((ROOT/"INPUT_MANIFEST.json").read_text())
    source_map={e["path"]:e for e in manifest}
    for e in manifest:
        p=ROOT/e["path"]
        assert p.stat().st_size==e["bytes"] and sha(p.read_bytes())==e["sha256"],e["path"]
    capture=json.loads((ROOT/"closedloop-capture01/CAPTURE_RESULT.json").read_text())
    protocol=json.loads((ROOT/"CLOSEDLOOP_PROTOCOL.json").read_text())
    primary=json.loads((ROOT/"closedloop-attempt01/CERTIFICATE_RESULT.json").read_text())
    assert capture["capture_source_sha256"]==EXPECTED["closedloop-capture-source01/capture.py"]
    assert capture["input_manifest_sha256"]==EXPECTED["INPUT_MANIFEST.json"]
    assert capture["backend_sha256"]==source_map["upstream/backend.py"]["sha256"]==protocol["backend_sha256"]
    assert primary["capture_anchors_sha256"]==EXPECTED["closedloop-capture01/CAPTURE_RESULT.json"]
    assert capture["frames_sha256"]==protocol["original_frames_sha256"]==EXPECTED["closedloop-capture01/python_frames.jsonl"]
    assert protocol["native_frames_sha256"]==EXPECTED["native-attempt01/native_frames.jsonl"]
    assert capture["observer_bit_invariance"] and capture["model_forward_calls"]==6 and capture["target_arrays_accessed"] is False
    primitive=check_rounding()
    rows=[];param_components=input_components=0
    for record in capture["records"]:
        seed=record["seed"];a=record["anchors"]
        params_path=f"inputs/{seed}_hcsn.npz"
        with zipfile.ZipFile(ROOT/params_path) as z:
            for key in ("input","bias","recurrent","readout","offset"):
                member="selected_"+key+".npy"
                shape,bits,metadata=read_npy(z.read(member))
                assert shape==a["parameters"][key]["shape"] and bits==a["parameters"][key]["bits"],(seed,key)
                param_components+=len(bits)
                rows.append({"seed":seed,"kind":"parameter","key":key,"archive":params_path,
                    "archive_sha256":source_map[params_path]["sha256"],"archive_git_blob":source_map[params_path]["git_blob"],
                    "member":member,"shape":shape,"components":len(bits),**metadata})
        data_path=f"inputs/data_{seed}.npz"
        with zipfile.ZipFile(ROOT/data_path) as z:
            shape,bits,metadata=read_npy(z.read("train_x.npy"))
        assert len(shape)==3 and shape[0]>=4 and shape[1:]==[40,5]
        chosen=bits[:4*40*5]
        assert a["input_shape"]==[4,40,5] and chosen==a["input_bits"],seed
        input_components+=len(chosen)
        rows.append({"seed":seed,"kind":"input","key":"train_x[:4]","archive":data_path,
            "archive_sha256":source_map[data_path]["sha256"],"archive_git_blob":source_map[data_path]["git_blob"],
            "member":"train_x.npy","source_shape":shape,"selected_shape":[4,40,5],"components":len(chosen),**metadata})
    assert len(capture["records"])==3 and param_components==795 and input_components==2400
    final={}
    for line in (ROOT/"native-attempt01/native_frames.jsonl").open():
        r=json.loads(line)
        if r["tick"]==39:final[(r["seed"],r["episode"],r["cell"])]=r["after"]
    assert len(final)==96
    final_components=0
    for record in capture["records"]:
        expected=[v for episode in range(4) for cell in range(8) for v in final[(record["seed"],episode,cell)]]
        assert expected==record["anchors"]["final_state_bits"]
        final_components+=len(expected)
    result={"schema":"hepta.research.hcsn-source-anchor-binding.v1","status":"passed",
       "source_sha256":sha(pathlib.Path(__file__).read_bytes()),"expected_artifact_hashes":EXPECTED,
       "raw_npy_member_checks":len(rows),"parameter_components":param_components,"input_components":input_components,
       "final_native_state_components":final_components,"rn32_boundary_controls":primitive,"records":rows,
       "numpy_imported":False,"model_imported":False,"forward_calls":0,"fits":0,"target_members_decoded":False,
       "executed_modules":"Python standard library: zipfile, ast, struct, fractions, json, hashlib",
       "prediction_and_feature_origin":"Retained original capture execution and observer parity; not recomputed by this read-only input/parameter binding check.",
       "source_chain_limit":"Hashes bind specified bytes and equality checks. They are not hardware attestation, proof that a remote host is honest, or a pre-commitment to an output hash before that output existed.",
       "elapsed_ns":time.perf_counter_ns()-start}
    (out/"ANCHOR_BINDING_RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ("status","source_sha256","raw_npy_member_checks","parameter_components","input_components","final_native_state_components","rn32_boundary_controls","forward_calls","elapsed_ns")}),flush=True)

if __name__=="__main__":main()
