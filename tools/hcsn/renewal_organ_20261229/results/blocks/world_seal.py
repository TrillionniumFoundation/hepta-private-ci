"""Projection and byte commitments only. The evaluator runs separately, after publication."""
from pathlib import Path
import json,sys,os,math,tempfile,subprocess,hashlib
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE)]
from world_data import TYPES,encode,key,check,visible,original
ARMS=('edited','initial','literal','linear','field','safe','raw','board','retained','local','nearest','no_split','no_pair','raw_shape','erased')
PAIRS=['edited/'+arm for arm in ARMS[1:]]
def sha(b):return hashlib.sha256(b).hexdigest()
def pins():
    p=HERE/'world_lock.json'
    raw=p.read_bytes()
    for n,h in json.loads(raw).items():
        f=(HERE.parents[1]/n).resolve()
        check(f.is_relative_to(HERE.parents[1]) and sha(f.read_bytes())==h,n)
    return sha(raw)
def project(root,part,cap=0):
    restricted=[]
    for group in TYPES:
        worlds=original(root,group,part)
        for w in (worlds[:cap]if cap else worlds):
            start=w['states'][0]
            seq=[]
            for a in w['notes']:
                if a['type']!='A0':continue
                t=a['start']
                check(type(t)is int and 0<=t<len(w['states'])-1 and a['finish']==t+1,'time')
                seq.append((t,[visible(w['states'][t],s,w['decoration'],w['side_length'])for s in a['notes']]))
            seq.sort(key=lambda p:p[0])
            ok=[i for i,z in seq]==list(range(len(w['states'])-1))
            restricted.append(dict(initial=start,complete=ok,steps=[v for _,v in seq]))
    return restricted
def visible_rows(ws):
    return [v for w in ws for step in w['steps'] for v in step]
def store_file(path,raw):
    with path.open('xb')as f:f.write(raw)
    return sha(raw)
def validate(cmd,n):
    check(type(cmd)is list and len(cmd)==4 and type(cmd[0])is int and 0<=cmd[0]<n,'slot')
    check(all(type(x)in (float,int)and math.isfinite(x)and abs(x)<=16 and x*256==round(x*256)for x in cmd[1:]),'coordinate')
class Worker:
    def __enter__(self):
        self.temp=tempfile.TemporaryDirectory()
        self.job=subprocess.Popen([sys.executable,'-I','-B',str(HERE/'world_worker.py')],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,cwd=self.temp.name,
            env=dict(LANG='C.UTF-8',PYTHONUTF8='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1',CUDA_VISIBLE_DEVICES=''))
        return self
    def predict(self,row,arm='all'):
        check(set(row)=={'text','side','board','decoration'},'observation')
        self.job.stdin.write(encode([arm,row]));self.job.stdin.flush()
        buf=self.job.stdout.readline()
        check(bool(buf),'no output')
        choices=json.loads(buf)
        check(set(choices)==(set(ARMS)if arm=='all'else {arm}),'arms')
        for a in choices.values():validate(a,len(row['board']))
        return choices
    def __exit__(self,kind,v,tb):
        self.job.stdin.close()
        rc=self.job.wait(timeout=15)
        tail=self.job.stdout.read()
        self.job.stdout.close()
        self.temp.cleanup()
        if not kind:check(rc==0 and not tail,'worker')
def panel(root,part,dest,cap=0):
    dest.mkdir(mode=0o700)
    worlds=project(root,part,cap)
    rows=visible_rows(worlds);n=len(rows)
    order=sorted(range(n),key=lambda i:key(['shuffle-v1',i]))
    answers=[None]*n
    with Worker()as client:
        for i in order:answers[i]=client.predict(rows[i])
    # Fresh interpreter and reverse schedule. Compare every action as serialized.
    with Worker()as client:
        for i in reversed(order):
            check(encode(client.predict(rows[i]))==encode(answers[i]),'schedule')
    out={arm:[]for arm in ARMS};offset=0;count=0
    with Worker()as client:
        for w in worlds:
            end=offset+sum(map(len,w['steps']))
            for arm in ARMS:
                single=[a[arm]for a in answers[offset:end]]
                line=[]
                if w['complete']:
                    board=w['initial']
                    for step in w['steps']:
                        obs=dict(step[0],board=board)
                        z=client.predict(obs,arm)[arm]
                        line.append(z)
                        board=[pt if slot!=z[0] else z[1:] for slot,pt in enumerate(board)]
                        count+=1
                out[arm].append(dict(independent=single,chain=line))
            offset=end
    check(offset==n,'span')
    q={k:store_file(dest/(k+'.json'),encode(v))for k,v in out.items()}
    m=dict(split=part,worlds=len(worlds),independent=n,chain_inputs=count,
           checked_reversals=n*len(ARMS),projection=key(worlds),outputs=q)
    return store_file(dest/'seal.json',encode(m))
def issue(source,dest,dry=False,cap=0):
    os.umask(0o077)
    check(cap==0 or (type(cap)is int and cap>0 and dry),'only train cap')
    dest.mkdir(mode=0o700)
    locked=pins()
    seals={}
    parts=['train']if dry else ['dev','test']
    for part in parts:seals[part]=panel(source/part,part,dest/part,cap)
    check(pins()==locked,'drift')
    release=dict(schema='blocks.single-action.v1',lock=locked,dry=dry,cap=cap,arms=ARMS,pairs=PAIRS,panels=seals)
    return store_file(dest/'release.json',encode(release))
if __name__=='__main__':
    mode,src,dest=sys.argv[1:4]
    check(mode in ('dry','seal'),'mode')
    print(issue(Path(src),Path(dest),mode=='dry',int(sys.argv[4])if len(sys.argv)>4 else 0))
