"""Compare the independently compiled full-range HIA core with the newer upstream vectors."""
import json
from pathlib import Path
import tempfile
import sys
from .native import Controller,need,pack,outcome,sha
from .workload import make


def run(root):
    base=root/"research/cell_system_review_20261229/temporal_v2/hia"
    pub=Path(__file__).resolve().parents[3]/"research"
    meta=json.loads((pub/"hcsn_main_delta12_20261229/SOURCES.json").read_bytes())
    raw=(base/"golden.json").read_bytes()
    from hashlib import sha1
    name=(base/"golden.json").relative_to(root).as_posix()
    f,=[x for x in meta["changes"] if x["filename"]==name]
    need(sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==f["sha"],"upstream vector bytes")
    rows=json.loads(raw)["rows"]
    need(len(rows)==512,"fixture size")
    service=json.loads((pub/"hcsn_temporal_hia_20261229/SERVICE.json").read_bytes())
    need(service["workload"]==sha((json.dumps(make(),sort_keys=True,separators=(",",":"))+"\n").encode()),"workload")
    need([(x["claim"],x["status"]) for x in service["checks"] if x["subject"]=="native_artifact"]
         ==[("encoding_check","proved"),("lowering_refinement","unsupported")],"public service record")
    with tempfile.TemporaryDirectory() as td:
        ctrl=Controller(td)
        need(ctrl.data["assembly"]==service["source"] and ctrl.data["core_sha256"]==service["core"]
             and ctrl.data["artifact_sha256"]==service["artifact"],"local build differs")
        inputs=set()
        valid=small=0
        from pathlib import Path as File
        extended=File(td)/"extended"
        extended.mkdir()
        alt=Controller(extended,41)
        need(alt.data["core_sha256"]==service["core"],"extended Core")
        for i,row in enumerate(rows):
            b=bytes.fromhex(row["input_hex"])
            target=bytes.fromhex(row["output_hex"])
            status=row["return_u32"]
            need(i==row["index"],"index")
            if not status:
                x,d,t,e,y,z=map(int,row["numeric_decimal"])
                need(b==pack(x,d,t,e),"input")
                need(outcome(x,d,t,e)==target==y.to_bytes(16,"big",signed=True)+z.to_bytes(8,"big",signed=True),"label")
                valid+=1
            else:
                need(target==bytes([165])*len(target),"reject expectation")
            if max(len(b),len(target))<=40:
                need(ctrl.bytes(b,len(target))==(status,target),"original ABI disagreement")
                small+=1
            need(alt.bytes(b,len(target))==(status,target),"extended ABI disagreement")
            inputs.add((b,len(target)))
        need((small,valid)==(511,499),"scope")
    return dict(source_commit=meta["commit"],golden_sha256=sha(raw),independent_artifact=ctrl.data["artifact_sha256"],
                original_matched=small,extended_artifact=alt.data["artifact_sha256"],extended_matched=len(rows),valid=valid,rejected=len(rows)-valid,distinct=len(inputs),service_execution=False,upstream_program_run=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2))
