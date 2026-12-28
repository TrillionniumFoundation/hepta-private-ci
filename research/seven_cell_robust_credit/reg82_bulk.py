from pathlib import Path
import sys,subprocess
from hashlib import sha256
from lineage_source import check,wire

if __name__=="__main__":
    checks={}
    for key,script,ref in (("search","grid","grid"),("domain","native","check"),("labels","score","score"),("review","review","review")):
        args=sys.argv[1:] if script in ("native","score") else []
        raw=subprocess.check_output([sys.executable,"-B","reg82_"+script+".py",*args])
        check(raw==Path("reg82_"+ref+".json").read_bytes())
        checks[key]=sha256(raw).hexdigest()
    sys.stdout.buffer.write(wire(checks))
