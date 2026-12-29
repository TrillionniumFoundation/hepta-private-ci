"""Conditional timing of externally checked active() readbacks. Read only sealed phase-161 inputs."""
from pathlib import Path
from collections import defaultdict,Counter
from io import BytesIO
from itertools import product
from zipfile import ZipFile
import sys,json,base64,hashlib
D=Path(__file__).resolve().parent
N=10**9
INPUT='02db9a7329a043a8ffd42a697ee864ba52e3b404da3ae460f73adf8cb221fa81'
LOGS=['only-v1.log','joint/only.log']
NAMES=['legacy-v2','authenticated-v1','growth-v2']
CHECKS=[15,16,17,20,21,31,32,37,48,51,52,55]
STEPS=('admit','activate','reopen','recover')
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def archive(source=None):
    if source is None:
        candidates=[D.parent/'phase_161_clock_geometry',D.parent/'clock161',D.parent/'clock-affine562.zip',D/'clock-affine562.zip']
        source=next((p for p in candidates if p.is_file()or (p/'00.b64').is_file()),None)
    if source is None:raise FileNotFoundError('pass the phase_161_clock_geometry directory or clock-affine562.zip')
    source=Path(source)
    if source.is_dir():
        publish=json.loads((D/'timeproof161-published.json').read_bytes())
        need(publish['after']==publish['dest']=='fa8411796b6ddd56418747aaf8fe7bd9174315d5','phase 161')
        items={Path(k).name:v for k,v in publish['files']}
        parts=[]
        for key in ('00.b64','01.b64'):
            b=(source/key).read_bytes()
            need(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==items[key],'recorded part')
            parts.append(b)
        data=base64.b64decode(b''.join(parts),validate=True)
    else:data=source.read_bytes()
    need(len(data)==157158 and sha(data)==INPUT,'sealed packet')
    with ZipFile(BytesIO(data))as z:
        files={p:z.read(p)for p in LOGS+['fixture.rs','bounds.json','register.json','clock131-published.json','report.json','joint/report.json']}
    for name in LOGS:need(sha(files[name])==json.loads(files['bounds.json'])['results'][name]['native_sha256'],'prior logs')
    published=json.loads(files['clock131-published.json']);joint=json.loads(files['joint/report.json'])
    need(published['tree']==joint['candidate'] and joint['blob']==json.loads(files['report.json'])['candidate_file']['blob'],'same test file')
    need(sha(files['fixture.rs'])=='90d7abe2127315d9fa525d69c581d45c99b7d2b6961a6e21c1b1d800315d435a','source')
    lines=files['fixture.rs'].decode().splitlines()
    for index,text in {23:'let value = action(seconds);',24:'let done = self.stamp();',31:'let value = action();',32:'let done = self.stamp();',
        101:'assert_eq!(receiver.active().unwrap(), (tip, height - 1));',102:'let active = timeline.observed("activate", |now| {',
        106:'assert_eq!(receiver.active().unwrap(), (id, height));',151:'assert_eq!(receiver.active().unwrap(), (id, height));',
        154:'assert_eq!(receiver.active().unwrap(), (id, height));'}.items():need(lines[index-1].strip()==text,'readback source')
    reg=json.loads(files['register.json'])
    need(len(reg['obligations'])==13 and all(v['status']=='open'for v in reg['obligations'].values()),'obligations')
    unknown=[t for values in reg['unknown_parameters'].values()for t in values.values()]
    need(unknown==[None]*18 and reg['production_activation']is False and reg['qualification']=='HOLD_NO_GO','unassigned')
    return files
def events(raw):
    rows=[json.loads(line.partition('PON_WALL_REOPEN ')[2])for line in raw.decode().splitlines()if 'PON_WALL_REOPEN 'in line]
    need([(v['owner'],v['height'])for v in rows]==[(o,h)for o in NAMES for h in range(1,56)],'three owner histories')
    need(raw.count(b'test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 1708 filtered out;')==1,'positive result')
    events=[];samples=[];hidden=[];prev=None
    for row in rows:
        o,h=row['owner'],row['height']
        if h>1:need(row['parent']==prev,'ordered chain')
        prev=row['id']
        pattern=(['open']if h==1 else[])+['admit','activate']+(['query']if h>=15 else[])
        if h in CHECKS:pattern+=['history_before','drop','reopen','recover','history_after','recheck']
        need([q[0]for q in row['events']]==pattern,'action ordering')
        for op,b,s,e,d in row['events']:
            samples.append(b)
            if op in ('open','drop','reopen','recover'):
                need(s is None and e is None,'clockless action')
            else:
                need(b[1]//N==s==e[1]//N and b[2]+1<e[0],'hidden entry sampling')
                samples.append(e);hidden.append([b[2],e[0],s])
            samples.append(d);events.append((o,h,op,b,s,e,d))
    need((len(samples),len(hidden),len(events))==(1905,561,672),'counts')
    need(all(x<y for x,v,y in samples)and all(a[2]<=b[0]and a[1]<b[1]for a,b in zip(samples,samples[1:])),'ordered readings')
    return events,samples,hidden
def project(ev):
    rows=[];first={};recover=None
    for i,(o,h,op,b,s,e,d)in enumerate(ev):
        if op not in STEPS:continue
        no,nh,nextop,b1,*_=ev[i+1]
        need(no==o and nextop==dict(admit='activate',activate=('admit'if h<15 else 'query'),reopen='recover',recover='history_after')[op],'next window')
        need(nh==h+int(op=='activate'and h<15),'same state boundary')
        x,y=d[2],b1[0];lo,hi=d[1]//N,b1[1]//N
        need(x+1<y and lo<=hi<=lo+1,'readback interval')
        if op=='admit':first=dict(owner=o,height=h,earliest=b[2],latest=e[0],sec=s)
        need((first['owner'],first['height'])==(o,h),'original admission')
        row=dict(owner=o,height=h,action=op,next=nextop,interval=[x,y],buckets=[lo,hi],
                 from_admit_seconds=[lo-first['sec'],hi-first['sec']],from_admit_ns=[x-first['latest'],y-first['earliest']])
        if s is not None:
            row.update(callback_seconds=[lo-s,hi-s],callback_ns=[x-e[0],y-b[2]],sampled=s)
        else:need(op in ('reopen','recover'),'no fabricated clock')
        if op=='recover':
            # b[0] is the start of the outer "recover" bracket. No attached receiver seconds.
            row.update(removed_interval=[b[0]-first['latest'],b[0]-first['earliest']],reset_interval=[x-b[0],y-b[0]])
            need(row['from_admit_ns']==[a+r for a,r in zip(row['removed_interval'],row['reset_interval'])],'split bound')
        rows.append(row)
    need(Counter(r['action']for r in rows)==dict(admit=165,activate=165,reopen=36,recover=36),'readback coverage')
    need(all(a['interval'][1]<b['interval'][0]for a,b in zip(rows,rows[1:])),'independent ordered windows')
    return rows
def labels(rows,field):
    out=Counter({'same':0,'later':0,'either':0})
    for r in rows:
        if field not in r:continue
        a,b=r[field]
        out[{(0,0):'same',(1,1):'later',(0,1):'either'}[a,b]]+=1
    return dict(out)
def offset_witnesses(samples,hidden,rows,expected):
    lo=max(w-y for x,w,y in samples);hi=min(w-x for x,w,y in samples)
    need([lo,hi+1]==expected and hi-lo==40,'all unit-rate integer offsets')
    varying=[r for r in rows if r['buckets'][0]!=r['buckets'][1]]
    need(len(varying)==2 and all(r['action']=='activate'for r in varying),'two ambiguous')
    choices=set()
    for b in range(lo,hi+1):
        need(all(x<=w-b<=y for x,w,y in samples),'joint sample positions')
        need(all((x+1+b)//N==(y-1+b)//N==s for x,y,s in hidden),'all possible strict ingress positions')
        bits=[]
        for event in rows:
            x,y=event['interval'];a,c=event['buckets']
            # Strict positions make the two choices independent of equal-time endpoint conventions.
            need((x+1+b)//N==a and (y-1+b)//N==c,'interior witnesses')
            if a!=c:bits.append([a-event['sampled'],c-event['sampled']])
        for u in product(*bits):choices.add(u)
    need(len(choices)==4,'all simultaneous labels')
    crossings=[dict(who=x['owner'],height=x['height'],next=x['next'],possible_seconds=x['buckets'],
            interior=[x['interval'][0]+1,x['interval'][1]-1])for x in varying]
    return dict(offsets=[lo,hi],independent_choices=sorted(choices),crossings=crossings)
def age(rows,key):
    points=[v for v in rows if key in v]
    def where(row):return [row['owner'],row['height'],row['action']]
    largest=[max(points,key=lambda row:row[key][k])for k in (0,1)]
    return dict(count=len(points),min_lower=min(v[key][0]for v in points),max_bounds=[row[key][i]for i,row in enumerate(largest)],
          lower_witness=where(largest[0]),upper_witness=where(largest[1]))
def analyze(files,name):
    ev,markers,ingress=events(files[name]);rows=project(ev)
    info=json.loads(files['bounds.json'])['results'][name]
    summary=offset_witnesses(markers,ingress,rows,info['offset_at_one'])
    direct=labels(rows,'callback_seconds');inherited={};timing={}
    for action in STEPS:
        group=[row for row in rows if row['action']==action]
        inherited[action]=labels(group,'from_admit_seconds')
        timing[action]=age(group,'from_admit_ns')
    removed=age(rows,'removed_interval');reset=age(rows,'reset_interval')
    need(reset['max_bounds'][1]<timing['recover']['min_lower'],'disjoint ages')
    flags=[[r['owner'],r['height'],r['action']]for r in rows if r.get('callback_seconds')==[1,1]]
    return dict(markers=len(markers),ingress=len(ingress),operations=len(ev),readbacks=len(rows),readbacks_after_clocked=direct,
        definite_next_second=flags,first_admission_to_active_seconds=inherited,first_admission_to_active_ns=timing,
        removed_when_reset_ns=removed,reset_to_recovery_read_ns=reset,
        rows_digest=sha(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()),witness=summary)
def main(files):
    reports={name:analyze(files,name)for name in LOGS};v=list(reports.values())
    sequence=[list(a)+list(b)for a,b in product(*(q['witness']['independent_choices']for q in v))]
    need(len(sequence)==16 and sorted(sequence)==list(map(list,product(range(2),repeat=4))),'two independent processes')
    total={k:sum(q['readbacks_after_clocked'][k]for q in v)for k in ('same','later','either')}
    need(total==dict(same=646,later=10,either=4),'recorded aggregate')
    return dict(native_inputs=INPUT,results=reports,total=total,simultaneous_assignments=len(sequence),
        ingress_time_for_clockless=False,production_activation=False,measurement_scope='local outer windows only',null_parameters=18,open_obligations=13)
if __name__=='__main__':print(json.dumps(main(archive(*sys.argv[1:])),sort_keys=True,indent=1))
