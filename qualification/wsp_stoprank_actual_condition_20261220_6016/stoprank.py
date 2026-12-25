"""Exact fixed-prime rank of the saved STOP equality rows."""
from pathlib import Path
import hashlib, json, os, resource, struct, sys, time, traceback
START, CPU = time.monotonic(), time.process_time()
P, N, D = 65537, 2288, 49
KEY = "wsp601614-stoprank-exact-20261220-v1"
COUNTS = dict(model=0, Actor=0, DP=0, LP=0, backward=0, optimizer=0,
    candidate_weight=0, prime_checks=0, mapped_rows=0, eliminated_rows=0,
    row_operations=0, inverse_columns=0, inverse_product_entries=0)
OUTPUTS = []

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def budget():
    need(time.process_time()-CPU <= 8, "CPU8")
    need(time.monotonic()-START <= 25, "wall25")

def audit(event, args):
    if event.startswith(("socket.", "subprocess.")) or event in (
        "os.system", "os.fork", "os.forkpty", "os.posix_spawn", "os.exec"):
        raise RuntimeError("forbidden process/network event: "+event)
    if event=="import" and args[0].split(".")[0] in (
        "numpy","scipy","torch","google","hepta_colab","socket","subprocess"):
        raise RuntimeError("forbidden import: "+args[0])
sys.addaudithook(audit)

def save(name, obj):
    raw=(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(raw)<=4194304, "output bound")
    with (OUT/name).open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    pin=dict(path=name,bytes=len(raw),sha256=sha(raw))
    OUTPUTS.append(pin)
    return pin

def read_pin(pin):
    path=Path(pin["path"])
    need(path.is_absolute() and path.is_file() and not path.is_symlink(), "input path")
    need(path.stat().st_size<=4194304, "input size")
    raw=path.read_bytes()
    need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"], "pin "+pin["role"])
    return raw

def limits():
    need(len(os.sched_getaffinity(0))==1, "one core")
    need(os.getpriority(os.PRIO_PROCESS,0)>=15, "nice15")
    for kind, value in ((resource.RLIMIT_CPU,(10,11)),
        (resource.RLIMIT_AS,(268435456,268435456)),
        (resource.RLIMIT_FSIZE,(4194304,4194304)),
        (resource.RLIMIT_NOFILE,(64,64))):
        need(resource.getrlimit(kind)==value, "process limit")

POW2={}
def word_mod(word):
    mag=word&0x7fffffffffffffff
    e=(mag>>52)&2047
    need(e!=2047 and mag<=0x3ff0000000000000, "finite H bounded by one")
    mant=mag&((1<<52)-1)
    power=-1074
    if e:
        mant+=1<<52
        power=e-1075
    if power not in POW2:
        POW2[power]=pow(2,power,P)
    value=mant*POW2[power]%P
    return (-value)%P if word>>63 else value

def row_mod(words, i):
    COUNTS["mapped_rows"]+=1
    return [word_mod(w) for w in words[i*48:(i+1)*48]]+[1]

def invert(matrix):
    aug=[list(row)+[int(i==j) for j in range(D)] for i,row in enumerate(matrix)]
    for col in range(D):
        budget()
        pivot=next((i for i in range(col,D) if aug[i][col]),None)
        need(pivot is not None,"inverse pivot")
        aug[col],aug[pivot]=aug[pivot],aug[col]
        scale=pow(aug[col][col],-1,P)
        aug[col]=[x*scale%P for x in aug[col]]
        for i in range(D):
            if i==col or not aug[i][col]:
                continue
            factor=aug[i][col]
            aug[i]=[(x-factor*y)%P for x,y in zip(aug[i],aug[col])]
            COUNTS["row_operations"]+=1
        COUNTS["inverse_columns"]+=1
    need(all(aug[i][j]==int(i==j) for i in range(D) for j in range(D)), "left identity")
    inverse=[row[D:] for row in aug]
    columns=list(zip(*inverse))
    for i,row in enumerate(matrix):
        budget()
        for j,column in enumerate(columns):
            need(sum(a*b for a,b in zip(row,column))%P==int(i==j), "M inverse identity")
            COUNTS["inverse_product_entries"]+=1
    return inverse

def run():
    limits()
    protocol_raw=Path(sys.argv[1]).read_bytes()
    protocol=json.loads(protocol_raw)
    need(protocol["scientific_key"]==KEY and protocol["prime"]==P,"frozen identity")
    own=Path(__file__).read_bytes()
    need(sha(own)==protocol["worker_sha256"],"worker source")
    pins=protocol["inputs"]
    need(len(pins)==6 and {p["role"] for p in pins}==
         {"H","MASK","LABEL","ROW","JOINT_WORKER","JOINT_PROTOCOL"},"six complete inputs")
    raw={p["role"]:read_pin(p) for p in pins}
    need(sum(map(len,raw.values()))<=2097152,"input total")
    save("INTENT.json",dict(schema="hepta.stoprank.intent.v1",scientific_key=KEY,
        protocol_sha256=sha(protocol_raw),worker_sha256=sha(own),inputs=pins,
        automatic_retry=False,reference_sources_executed=False))
    need(all(P%d for d in range(2,257)),"fixed prime trial division")
    COUNTS["prime_checks"]=1
    need(len(raw["H"])==N*48*8 and len(raw["MASK"])==N*6 and len(raw["LABEL"])==N,"fixed shapes")
    masks,labels=raw["MASK"],raw["LABEL"]
    need(all(x in (0,1) for x in masks),"binary masks")
    need(all(a<6 and masks[i*6+a] for i,a in enumerate(labels)),"legal targets")
    rows=json.loads(raw["ROW"])["rows"]
    need(len(rows)==N and all(isinstance(r,dict) for r in rows),"complete identities")
    words=[x[0] for x in struct.iter_unpack("<Q",raw["H"])]
    need(all((w&0x7fffffffffffffff)<=0x3ff0000000000000 for w in words),"all H finite bounded")
    stop=[i for i,a in enumerate(labels) if a==0 and masks[i*6+4] and masks[i*6+5]]
    strict=[(i,a,b) for i,a in enumerate(labels) if a in (4,5)
            for b in (0,4,5) if b<a and masks[i*6+b]]
    basis, selected, matrix = {}, [], []
    for i in stop:
        budget()
        original=row_mod(words,i)
        reduced=list(original)
        COUNTS["eliminated_rows"]+=1
        for col in range(D):
            value=reduced[col]
            if not value:
                continue
            if col in basis:
                reduced=[(x-value*y)%P for x,y in zip(reduced,basis[col])]
                COUNTS["row_operations"]+=1
            else:
                scale=pow(value,-1,P)
                basis[col]=[x*scale%P for x in reduced]
                selected.append(i); matrix.append(original)
                break
        if len(basis)==D:
            break
    full=len(basis)==D
    inverse=invert(matrix) if full else None
    first=None
    if strict:
        i,a,b=strict[0]
        beta=[0,0,0,0,-1,1]
        first=dict(position=i,identity=rows[i],target=a,competitor=b,
            beta_sign=1 if beta[a]-beta[b]>0 else -1,
            strict_lower_bound_at_least="1/1073741824",
            H_row_sha256=sha(raw["H"][i*384:(i+1)*384]))
    witness=dict(prime=P,rank_mod_prime=len(basis),rational_rank_lower_bound=len(basis),
        columns=D,stop_positions_complete=stop,strict_terminal_comparison_count=len(strict),
        selected_rows=[dict(position=i,identity=rows[i],
            H_row_sha256=sha(raw["H"][i*384:(i+1)*384])) for i in selected],
        matrix_mod_prime=matrix,inverse_mod_prime=inverse,
        inverse_product_identity_verified=full,strict_terminal_first=first)
    wp=save("EXACT_RANK_WITNESS.json",witness)
    budget()
    return dict(schema="hepta.stoprank.result.v1",scientific_key=KEY,status="complete",
        prime=P,full_rational_column_rank_proved=full,rational_rank_lower_bound=len(basis),
        stop_rows=len(stop),strict_terminal_comparisons=len(strict),
        frozen_inner_LP_infeasible_proved=bool(full and strict),
        actual_binary64_model_infeasible_proved=False,arbitrary_weight_space_infeasible_proved=False,
        quality_or_profit_admission=False,original_cloud_job_retried=False,
        reference_sources_executed=False,automatic_retry=False,
        protocol_sha256=sha(protocol_raw),witness=wp)

if __name__=="__main__":
    OUT=Path(sys.argv[2])
    need(OUT.is_dir() and not OUT.is_symlink() and not any(OUT.iterdir()),"fresh output")
    try:
        result=run()
        code=0
    except BaseException as e:
        result=dict(schema="hepta.stoprank.result.v1",scientific_key=KEY,status="failed",
            error_type=type(e).__name__,error=str(e),traceback=traceback.format_exc(),
            automatic_retry=False)
        code=1
    result.update(counts=COUNTS,CPU_seconds=time.process_time()-CPU,
        wall_seconds=time.monotonic()-START,outputs=list(OUTPUTS),exit_code=code)
    save("RESULT.json",result)
    print(json.dumps(dict(status=result["status"],exit_code=code,
        frozen_inner_LP_infeasible_proved=result.get("frozen_inner_LP_infeasible_proved"))))
    sys.exit(code)
