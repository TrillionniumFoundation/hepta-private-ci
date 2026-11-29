import hashlib,json,os,resource,shlex,signal,time
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(3,3))
resource.setrlimit(resource.RLIMIT_AS,(67108864,67108864))
signal.alarm(5)
root=Path("/home/alex/.config/systemd/user")
units=("heptatrader-laya-trainer.service","heptatrader-laya-evaluator.service","heptatrader-execution.service")
rows=[]
for unit in units:
    p=root/unit
    try:
        with p.open("rb") as f: raw=f.read(65537)
        if len(raw)>65536: raise RuntimeError("unit file cap")
        lines=raw.decode("utf-8").splitlines()
        execs=[x.split("=",1)[1] for x in lines if x.startswith("ExecStart=")]
        paths=[];flags=[]
        for command in execs:
            for tok in shlex.split(command):
                if tok.startswith("--"): flags.append(tok.split("=",1)[0])
                value=tok.split("=",1)[-1] if tok.startswith("--") else tok
                if value.startswith(("/home/alex/","/usr/bin/")) and not any(c.isspace() for c in value) and "?" not in value:
                    paths.append(value)
        rows.append({"unit":unit,"path":str(p),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"exec_absolute_paths":paths,"option_names":flags,"environment_values_returned":False})
    except (OSError,UnicodeError,RuntimeError,ValueError) as e: rows.append({"unit":unit,"error":type(e).__name__+": "+str(e)})
print(json.dumps({"schema":"hepta.pocket4.unit-path-observation.v1","observed_unix_ms":int(time.time()*1000),"units":rows,"model_calls":0,"file_writes":0,"service_mutations":0},sort_keys=True),flush=True)
