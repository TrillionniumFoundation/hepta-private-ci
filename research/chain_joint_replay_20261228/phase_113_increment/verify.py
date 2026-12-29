"""Independent unpacking, byte counting and two isolated activation replays."""
import hashlib, sys, struct, json, subprocess, shutil, tempfile, runpy
from pathlib import Path
D=Path(__file__).resolve().parent
def need(x):
    if not x:raise ValueError("mismatch")
def h(b):return hashlib.sha256(b).hexdigest()
def load(f):return json.loads((D/f).read_bytes())
def job(req):
    return json.loads(subprocess.check_output([sys.executable,'-IB' if __debug__ else '-IBO','install.py',str(req[0])],cwd=req[1],timeout=40))
def independent(x,ds,step):
    pos=0
    raw=struct.unpack('<771H',x)
    out=[]
    for start in range(0,771,step):
        width=ds[pos]
        pos+=1
        count=min(771-start,step)
        for j in range(count):
            v=sum(((ds[pos+(width*j+b)//8]>>((width*j+b)%8))&1)<<b for b in range(width))
            n=(v>>1)^-(v&1)
            out.append((raw[start+j]+n)%65536)
        pos+=(count*width+7)//8
    need(pos==len(ds))
    return struct.pack('<771H',*out)
def main():
    s=runpy.run_path(str(D/'delta113.py'))
    q=s['test']()
    need(s['wire'](q)==(D/'delta113.json').read_bytes())
    cloud=load('provider.json')
    need(h((D/'delta113.py').read_bytes()) in cloud[1]['output'])
    need('NO_READY_ACCOUNT' in cloud[0]['output'] and 'not_dispatched COLAB_RUNTIME_NOT_TASK_OWNED' in cloud[1]['output'])
    matrix=[s['raw'][:1542],s['raw'][1542:3084],s['load']()]
    checks=0
    for item in q['pairs']:
        i,j=item['old'],item['new']
        a,b=[s['canonical'](matrix[z],int(z>0)) for z in (i,j)]
        for cost,k,n,root,patch in item['variants']:
            ds=s['encode'](a,b,k)
            need(len(ds)==n and h(ds)==patch and cost==186+n)
            r=independent(struct.pack('<771h',*a),ds,k)
            need(r==struct.pack('<771h',*b))
            checks+=1
    totals=[]
    for i in range(2):
        with tempfile.TemporaryDirectory()as tmp:
            p=Path(tmp)
            for name in ['install.py','codec.py','peer.py','routes.json',f's113old{i}.json',f's113patch{i}.json']:
                shutil.copyfile(D/name,p/name)
            x=job((i,p))
        old=load(f's113old{i}.json')
        alt=load(f's113old{1-i}.json')
        d=load(f's113patch{i}.json')
        src,desc,tgt,diff=[bytes.fromhex(b)[4:] for _,b in (*old['frames'],alt['frames'][0],d['frames'][0])]
        need(independent(src,diff,24)==tgt==matrix[2-i])
        need(x['old']==h(src) and x['target']==h(tgt))
        need(x['source_frame']==1582 and x['transfer']==1430 and len(desc)==106 and len(diff)==1244)
        totals.append(x)
    return dict(program='public-113',routes=totals,independent_decodes=checks,matched=True,
                costs=[[p['old'],p['new'],p['best'][0],p['policy']]for p in q['pairs']],
                frames=sum(x['source_frame']+x['transfer']for x in totals),production=False,cloud_completed=False,domains=1)
if __name__=='__main__':
    result=json.dumps(main(),sort_keys=True,indent=2)+'\n'
    if sys.argv[1:]==['--check']:need(result==(D/'verified.json').read_text())
    else:sys.stdout.write(result)
