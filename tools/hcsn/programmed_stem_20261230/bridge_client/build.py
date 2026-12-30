from pathlib import Path
from zipfile import ZipFile,ZipInfo
from hashlib import sha256
import tempfile,shutil,subprocess,json
HERE=Path(__file__).resolve().parent
def build():
    d8=shutil.which('d8')
    if not d8:raise ValueError('D8 unavailable')
    with tempfile.TemporaryDirectory(dir=HERE) as t:
        root=Path(t)
        src=HERE/'HeptaRows.java'
        subprocess.run(['/usr/bin/javac','--release','8','-Xlint:-options','-g:none','-encoding','US-ASCII','-d',t,str(src)],check=True)
        out=root/'dex'
        out.mkdir()
        compiled=root/'HeptaRows.class'
        subprocess.run([d8,'--min-api','26','--release','--no-desugaring','--output',str(out),str(compiled)],check=True)
        dex=(out/'classes.dex').read_bytes()
        with ZipFile(root/'HeptaRows.jar','x') as jar:
            jar.writestr(ZipInfo('classes.dex',(1980,1,1,0,0,0)),dex)
        dest=HERE/'.build'
        dest.mkdir(exist_ok=True)
        info={}
        for p in [src,compiled,out/'classes.dex',root/'HeptaRows.jar']:
            b=p.read_bytes()
            if p!=src:
                path=dest/p.name
                if path.exists():
                    if path.read_bytes()!=b:raise ValueError('previous output')
                else:
                    with path.open('xb') as f:f.write(b)
            info[p.name]=[len(b),sha256(b).hexdigest()]
        return info
if __name__=='__main__':print(json.dumps(build(),sort_keys=True))
