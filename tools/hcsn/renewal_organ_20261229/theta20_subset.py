"""Candidate retrieval and time alignment. Test labels are never read."""
from pathlib import Path
from hashlib import sha256
import sys,json,time
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_seek import Search,prepare,frames,response,check,file
from film_ear import audio,project
from film_graph import REL
from film_predict import read
def gallery(root):
    import zipfile,io
    archive,dictionary=root
    check(file(dictionary)=='9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661','entity dictionary')
    check(file(archive)=='0e2bbd1d58a3ec75a1e8d14c3eef594630f2664b638356a54dbe5bfafebb2833','gallery')
    raw=dictionary.read_text().splitlines()
    names=[]
    for i,line in enumerate(raw):
        n,label=line.split('\t')
        check(n==str(i) and label,'dict')
        names.append(label)
    check(len(names)==len(set(names))==43234,'size')
    bank=[None]*len(names)
    with zipfile.ZipFile(archive) as z:
        check(len(z.infolist())==4096,'cardinality')
        for entry in z.infolist():
            check(entry.filename.endswith('.npy') and entry.file_size<1000000,'entry')
            idx=int(entry.filename[:-4].split('-')[-1])
            check(0<=idx<len(bank) and bank[idx] is None,'entity identifier')
            x=np.load(io.BytesIO(z.read(entry)),allow_pickle=False)
            check(x.dtype.kind=='f' and x.ndim==2 and x.shape[1]==20 and
                  0<len(x)<=4096 and np.isfinite(x).all(),'record')
            bank[idx]=x
    return [s for s,x in zip(names,bank) if x is not None],[v for v in bank if v is not None]
from theta20_native import Native
from theta20_rank import compare
def run(archive,labels,folder,elf):
    tic=time.monotonic()
    names,voice=gallery((archive,labels))
    check(len(voice)==4096,'subset')
    q=audio(folder,'train.npz')
    op=Native(elf)
    x=op.encode([prepare(v) for v in q])
    y=op.encode([prepare(v) for v in voice])
    ans=compare(Search(),x,y)
    return dict(answer=ans,program=file(Path(__file__)),elapsed=time.monotonic()-tic,archive=file(archive))
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
