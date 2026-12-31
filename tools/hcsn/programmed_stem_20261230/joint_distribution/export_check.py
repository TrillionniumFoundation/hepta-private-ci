"""Export one tier at a time in a new ephemeral directory and compare all original files."""
import hashlib,json,sys,tempfile,shutil
from pathlib import Path
P=Path(__file__).resolve().parent.parent/'joint_portable'
sys.path.insert(0,str(P))
from restore import run
def check(original,location,key):
    enough=640000000 if key=='05' else 1100000000
    if shutil.disk_usage(location).free<enough:raise OSError('insufficient temporary space')
    src=original/key
    with tempfile.TemporaryDirectory(dir=location) as tmp:
        folder=Path(tmp)
        r=run(key,output=folder)
        assert sorted(p.name for p in folder.iterdir())==sorted(p.name for p in src.iterdir())
        digest=hashlib.sha256()
        physical=set()
        for p in sorted(folder.iterdir()):
            ref=src/p.name
            blob=p.read_bytes()
            assert blob==ref.read_bytes() and not p.is_symlink()
            digest.update(p.name.encode()+b'\0'+hashlib.sha256(blob).digest())
            physical.add(p.stat().st_ino)
        assert len(physical)==r['distinct_chunks']+1
        return dict(all_files=r['counts']['chunks']+1,all_names_and_data=digest.hexdigest(),distinct_inodes=len(physical),
                    tier=key,manifest=r['manifest'],physical_chunk_bytes=r['unique_bytes'])
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    w=Path(sys.argv[1])
    print(json.dumps([check(w/'joint',w/'portable',k) for k in ('05','10')],indent=1,sort_keys=True))
