"""Offline check. Optionally rebuild facts from the verified original files as well."""
from pathlib import Path
from hashlib import sha256
import sys,subprocess,json
ROOT=Path(__file__).resolve().parent


def main():
    names=['capture_facts.json','capture_certificate.json']
    commands=[['capture_certificate.py']]
    if len(sys.argv)==2:commands.insert(0,['capture_readback.py',str(Path(sys.argv[1]).resolve())])
    elif len(sys.argv)>2:raise ValueError('expected [source root]')
    for args in commands:
        output=subprocess.check_output([sys.executable,'-I','-B',*args],cwd=ROOT,timeout=180)
        name=names[0] if len(args)==2 else names[1]
        if output!=(ROOT/name).read_bytes():raise ValueError('mismatch '+name)
    return dict(source_rebuilt=len(commands)==2,
                files={p:sha256((ROOT/p).read_bytes()).hexdigest() for p in names})


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
