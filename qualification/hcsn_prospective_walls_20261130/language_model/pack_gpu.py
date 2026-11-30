"""Build self-contained GPU panel. Publish text and receiver provenance separately."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import zlib

def main():
    ap=argparse.ArgumentParser();ap.add_argument("raw",type=Path);ap.add_argument("out",type=Path);a=ap.parse_args()
    here=Path(__file__).resolve().parent
    program=(here/"lm.py").read_text().rsplit('if __name__=="__main__":',1)[0]
    projected=json.dumps([row[-4:] for row in json.loads((here/"receiver.json").read_text())],separators=(",",":"))
    compressed=base64.b85encode(zlib.compress(a.raw.read_bytes(),9)).decode("ascii")
    footer='''
def gpu_bundle():
    import base64,zlib
    root=Path("/kaggle/working") if Path("/kaggle/working").is_dir() else Path.cwd()
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required by preregistered character LM training panel")
    device=torch.device("cuda:0")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    torch.cuda.init()
    raw=zlib.decompress(base64.b85decode(PACKED_CORPUS))
    assert hashlib.sha256(raw).hexdigest()==CORPUS_HASH
    table=torch.tensor(TERMINAL_FEATURES,dtype=torch.float32)
    result={"source_sha256":CORPUS_HASH,"device":torch.cuda.get_device_name(device),
        "compute_capability":list(torch.cuda.get_device_capability(device)),
        "torch":torch.__version__,"cuda":torch.version.cuda,"models":[]}
    print(json.dumps({k:v for k,v in result.items() if k!="models"}),flush=True)
    for arm in ("hepta","lif","transformer","direct"):
        record=run_arm(raw,table,arm,17,device,True)
        result["models"].append(record)
        (root/"partial_lm.json").write_text(json.dumps(result,separators=(",",":"),allow_nan=False))
        print(arm,{k:(v["train_tokens"],v["validation"]["bpc"]) for k,v in record["budgets"].items()},flush=True)
    (root/"result.json").write_text(json.dumps(result,separators=(",",":"),allow_nan=False)+"\\n")
    print("completed panel",hashlib.sha256((root/"result.json").read_bytes()).hexdigest(),flush=True)

if __name__=="__main__": gpu_bundle()
'''
    packed=program+"\nPACKED_CORPUS="+repr(compressed)+"\nTERMINAL_FEATURES="+projected+"\n"+footer
    compile(packed,str(a.out),"exec")
    a.out.write_text(packed)
    print(len(packed),hashlib.sha256(packed.encode()).hexdigest())

if __name__=="__main__":main()
