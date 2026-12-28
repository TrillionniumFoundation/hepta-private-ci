from hashlib import sha256
from pathlib import Path
import subprocess,sys
import artifact_set as ar

def run(root):
    ar.HERE=Path.cwd()
    ar.compiler_tree(root)
    items=["grouphead","priorpoint","panelpick","transfercount"]
    names={k:k for k in items}
    sizes={k:5 if k=="grouphead" else (2 if k=="priorpoint" else 3) for k in items}
    pins={}
    tmp=ar.HERE/"first"
    tmp.mkdir()
    for name in items:
        obj=tmp/(name+".o")
        so=tmp/(name+".so")
        subprocess.run([sys.executable,"-B","-E","-s","-m","hepta","build","--backend","native",
                        "--kind","object",ar.HERE/(name+".hepta"),"-o",obj],
                       cwd=root,stdout=subprocess.PIPE,check=True)
        subprocess.run(["ld","-shared","-z","noexecstack","-o",so,obj],check=True)
        pins[name]=sha256(so.read_bytes()).hexdigest()
    ar.build_pinned(root,ar.HERE/"native",names,sizes,pins)
    sys.stdout.buffer.write((ar.HERE/"native/manifest.json").read_bytes())

if __name__=="__main__":
    run(Path(sys.argv[1]).resolve())
