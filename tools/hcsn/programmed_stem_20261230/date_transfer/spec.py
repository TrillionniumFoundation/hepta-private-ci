"""Two versioned DateParser specifications. Only aggregate reports are exported."""
from dates import *
import hashlib
from urllib.request import Request,urlopen
SRC=json.loads((ROOT/'INPUTS.json').read_bytes())
def enc(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def profile():
    files=['INPUTS.json','PLAN_ZH.md','FIELD.json','dates.py','spec.py','evaluate.py',
           '../dialogue_date/clock.py','../dialogue_date/ROWS.json','../hia_theta.py']
    files.extend('../loop_field/'+k for k in ('__init__.py','network.py','weights.py','block.py','portable.py','csr.c','WEIGHTS.json'))
    return sha(enc({k:sha((ROOT/k).read_bytes()) for k in files}))
def raw(lang,folder,fetch=False):
    obj,n=SRC['files'][lang]
    src=folder/(lang+'.json')
    guard(not src.is_symlink())
    exists=src.exists()
    if fetch and not exists:
        url='/'.join(('https://raw.githubusercontent.com',SRC['repo'],SRC['ref'],'Specs/DateTime',lang,'DateParser.json'))
        with urlopen(Request(url,headers={'Accept-Encoding':'identity'}),timeout=60) as f:
            guard(f.url.startswith('https://') and f.status==200)
            data=f.read(n+1)
    else:data=src.read_bytes()
    guard(len(data)==n and hashlib.sha1(('blob '+str(n)+'\0').encode()+data).hexdigest()==obj)
    if not exists:
        with src.open('xb') as f:f.write(data)
    return json.loads(data.decode('utf-8-sig'))
def run(folder):
    pin=profile()
    folder.mkdir(exist_ok=True)
    output={}
    diag={}
    for lang in sorted(SRC['files']):
        rows=[]
        c=Counter()
        for item in raw(lang,folder,True):
            t=item['Input']
            ref=(item.get('Context') or {}).get('ReferenceDateTime')
            results,edges=infer(lang,t,ref)
            rows.append(results)
            c.update(n=1,total_edges=max(0,edges),over_capacity=int(edges<0),with_ref=int(getref(ref)!=None),
                     with_edges=int(edges>0),symbols=len(t),network_steps=(2*len(t)+edges if edges>0 else 0))
        output[lang]=rows
        diag[lang]=c
    return dict(output=output,profile=pin,decisions=sha(enc(output)),calls=C.CALLS,stats=diag,actions=0)
def smoke():
    r='2024-02-28T09:00:00'
    for lang,s,expected in [
        ('English','Leave tomorrow','2024-02-29'),('Chinese','明天出发','2024-02-29'),
        ('English','Leave in two weeks','2024-03-13'),('Chinese','两周后出发','2024-03-13'),
        ('English','Meet on May 25, 2024','2024-05-25'),('Chinese','五月二十五日见','2024-05-25'),
        ('English','2024-02-29','2024-02-29'),('Chinese','下周一','2024-03-04')]:
        pred,_=infer(lang,s,r)
        guard(len(pred['loop'])==1 and pred['loop'][0][3]==expected)
    guard(infer('English','2023-02-29',r)[0]['loop']==[])
    guard(infer('Chinese','😀明天',r)[0]['loop'][0][:2]==[2,2])
    guard(infer('Chinese','明天',None)[0]['loop']==[])
    guard(infer('English','today and tomorrow',r)[0]['loop'][1][3]=='2024-02-29')
    print(profile())
if __name__=='__main__':
    if sys.argv[1:]==['smoke']:smoke()
    else:
        folder,out=map(Path,sys.argv[1:])
        x=run(folder)
        with out.open('xb') as f:f.write(enc(x))
        print(x['profile'],x['decisions'],x['stats'])
