"""Post-freeze consumer parity check. Pass original bytes one recording at a time."""
import io,sys,wave,json
import numpy as np
from zipfile import ZipFile
from pathlib import Path
from spoken import Spoken,decide
from grade import load
from corpus import names
from intake import need,verify


def check(page,folder):
    verify()
    organ=Spoken(page)
    data,meta=load(folder,'HELD')
    extra,other=load(folder,'OTHER')
    data.update(extra)
    out={}
    def consume(k,chunks):
        if k+'_joint' not in data:return
        y=decide(data[k+'_joint'])
        target=np.where(data[k+'_admit'],y,-1)
        count=diff=0
        rates={}
        for j,b in enumerate(chunks):
            with wave.open(io.BytesIO(b),'rb')as w:
                t=w.getframerate()
            rates[t]=rates.get(t,0)+1
            rec=organ.hear_wav(b)
            need(rec['authority']=='DENY_ALL' and rec['external_actions']==0)
            actual=rec['digit']
            diff+=int(actual!=(int(target[j]) if target[j]>=0 else None))
            count+=1
        need(count==len(target))
        out[k]=dict(n=count,disagree=diff,rates=rates)
    with ZipFile(folder/'source.zip')as file:
        index={m.filename.split('/')[-1]:m for m in file.infolist()
               if '/recordings/' in m.filename and m.filename.endswith('.wav')}
        for k in ('same','held'):
            consume(k,(file.read(index[name])for name in names(k)))
    missing=other['external_source']['missing']
    consume('different',((folder/f'v{i:03d}.bin').read_bytes() for i in range(120) if i not in missing))
    return out


if __name__=='__main__':
    print(json.dumps(check(*map(Path,sys.argv[1:3])),sort_keys=True,indent=1))
