"""Restore only frozen inputs from complete evidence into a new directory."""
from pathlib import Path,PurePosixPath
import hashlib,json,subprocess,sys,zipfile
def main(archive,destination):
    archive=Path(archive);destination=Path(destination).resolve();destination.mkdir(exist_ok=False)
    assert hashlib.sha256(archive.read_bytes()).hexdigest()=='2404a7a2aeba4418eba1a3e5e0537c28a30d31fbd4b2c71a248161cb6426a9be'
    with zipfile.ZipFile(archive) as z:
        b=z.read('PROTOCOL.json');expected=hashlib.sha256(b).hexdigest()
        assert expected=='6ae8d21b0f2c37ce72b7185d46d630512c9861724d7e773dde9d69c0936946e2'
        for name,identity in json.loads(b)['files'].items():
            q=PurePosixPath(name);assert not q.is_absolute() and '..' not in q.parts
            data=z.read(name);assert len(data)==identity['bytes'] and hashlib.sha256(data).hexdigest()==identity['sha256']
            f=destination/q;f.parent.mkdir(exist_ok=True,parents=True);f.write_bytes(data)
        (destination/'PROTOCOL.json').write_bytes(b)
    subprocess.run([sys.executable,'-B',str(destination/'coordinator.py'),expected],check=True)
if __name__=='__main__':main(sys.argv[1],sys.argv[2])
