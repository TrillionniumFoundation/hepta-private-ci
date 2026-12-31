"""Re-run each checked computation without mutating a receipt."""
import subprocess,sys,pathlib,json,hashlib
D=pathlib.Path(__file__).resolve().parent

def clean(name,obs):
    if name=="streams":
        for record in obs["methods"].values():record.pop("timing",None)
    return json.dumps(obs,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
if __name__=="__main__":
    matches={}
    for name in ("exhaust","bounded","frontier","certify","streams","audit"):
        command=[sys.executable,"-IB",str(D/(name+".py"))]
        if name=="audit":command.append("--scalar")
        result=clean(name,json.loads(subprocess.check_output(command)))
        expected=clean(name,json.loads((D/(name.upper()+".json")).read_text()))
        if result!=expected:raise ValueError("replay mismatch: "+name)
        matches[name]=hashlib.sha256(result).hexdigest()
    print(json.dumps(matches,sort_keys=True,separators=(",",":"),allow_nan=False))
