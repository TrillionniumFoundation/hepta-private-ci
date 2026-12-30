"""Read only numeric evidence from a pinned synthetic SmallHCSN benchmark."""
from pathlib import Path
import sys,json,hashlib,struct,math,re,zipfile,tarfile,io,lzma,base64
from collections import Counter
from statistics import mean
ROOT=Path(__file__).resolve().parent
LIMIT=1024*1024
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def store(p,item):
    with p.open('xb') as f:f.write(pack(item)+b'\n')
def unpack(t,b):
    need(len(b)==t['bytes'] and sha(b)==t['sha256'],'archive identity')
    d=lzma.LZMADecompressor(format=lzma.FORMAT_XZ,memlimit=32*LIMIT)
    raw=d.decompress(b,max_length=LIMIT)
    need(d.eof and not d.unused_data and len(raw)<LIMIT,'xz bound')
    entries={v['path']:v for v in t['members']}
    files={}
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as archive:
        for member in archive:
            name=member.name
            need(member.isreg() and not member.issparse() and len(files)<5 and name in entries and name not in files and not name.startswith('/') and '..' not in name.split('/'),'tar')
            meta=entries[name]
            need(member.size==meta['bytes'] and 0<=member.size<LIMIT,'member size')
            payload=archive.extractfile(member).read()
            need(sha(payload)==meta['sha256'],'member digest')
            files[name]=payload
    need(files.keys()==entries.keys(),'members')
    return files
def zipped(b):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        files=z.infolist()
        need(len(files)<=512 and len({f.filename for f in files})==len(files),'zip inventory')
        need(all(f.compress_type in (0,8) and f.flag_bits&1==0 and not f.filename.startswith('/') and '..' not in f.filename.split('/') for f in files),'zip type')
        need(sum(f.file_size for f in files)<=2*LIMIT,'zip total')
        for f in files:
            with z.open(f) as w:
                data=w.read(2*LIMIT+1)
            need(len(data)==f.file_size,'zip length')
            yield f.filename,data
def npz(b,features=False):
    out={}
    for name,p in zipped(b):
        if features and name in ('margin.npy','ids.npy'):continue
        need(name.endswith('.npy') and p[:8]==b'\x93NUMPY\x01\x00','npy format')
        start=10+struct.unpack_from('<H',p,8)[0]
        need(start<=256,'header length')
        m=re.fullmatch(r"\{'descr': '(<f8|<i8)', 'fortran_order': False, 'shape': \(([\d ,]*)\), \} *\n",p[10:start].decode('ascii'))
        need(m,'npy header')
        dims=tuple(int(x) for x in m[2].split(',') if x.strip())
        shape={'x':(12,128,6),'late':(128,),'y':(128,)}.get(name[:-4]) if features else (12,128,2)
        need(dims==shape and m[1]==('<i8' if name in ('late.npy','y.npy') else '<f8'),'npy shape')
        arr=struct.unpack('<'+str(math.prod(dims))+('q' if m[1]=='<i8' else 'd'),p[start:])
        need(all(math.isfinite(v) for v in arr),'nonfinite')
        out[name[:-4]]=arr
    return out
def evaluate(z,y,late):
    acc=early=0;ce=br=0.
    for i,v in enumerate(y):
        j=2*(11*128+i)
        d=z[j+1]-z[j]
        acc+=int((d>0)==v)
        j=2*((late[i]-1)*128+i)
        early+=int((z[j+1]>z[j])==v)
        signed=(1-2*v)*d
        loss=max(0.,signed)+math.log1p(math.exp(-abs(signed)))
        ce+=loss;br+=2*(1-math.exp(-loss))**2
    return dict(accuracy=acc/128,pre_late_accuracy=early/128,cross_entropy=ce/128,brier=br/128)
def direct(test,weights):
    # The update sees only the current six input channels. Labels and arrival
    # offsets are introduced later by the scoring function.
    x=test['x'];Q=weights['Q'];runs=[]
    for i in range(128):
        acc=[0,0];events=[0,0];pre=[];raw=0.;base=0;last=None
        for t in weights['clock']:
            p=(t*128+i)*6
            for k,(value,mask) in enumerate(weights['slots']):
                need(x[p+mask] in (0.,1.),'event mask')
                if x[p+mask]==1:
                    acc[k]=round(x[p+value]*Q);events[k]+=1
                    if k==1:last=t
                base+=round(x[p+value]*Q);raw+=x[p+value]
            net=sum(a*w for a,w in zip(acc,weights['head']))-weights['threshold']
            pre.append(int(net>0))
        need(events==[1,1],'events')
        runs.append((pre,int(base>0),int(acc[0]>0),int(acc[1]>0),int(acc[0]-acc[1]>0),abs(net),abs(raw),last))
    y=test['y'];late=test['late']
    need(all(z[-1]==l and 4<=l<=6 and v in (0,1) for z,l,v in zip(runs,late,y)),'arrivals')
    return dict(n=128,correct=sum(z[0][-1]==v for z,v in zip(runs,y)),before_arrival=sum(z[0][l-1]==v for z,l,v in zip(runs,late,y)),
        additive_correct=sum(z[1]==v for z,v in zip(runs,y)),a_only=sum(z[2]==v for z,v in zip(runs,y)),
        b_only=sum(z[3]==v for z,v in zip(runs,y)),minus_b=sum(z[4]==v for z,v in zip(runs,y)),
        min_q24_abs=min(z[5] for z in runs),min_f64_abs=min(z[6] for z in runs))
def context(cache,mapping):
    refs=json.loads(mapping.read_bytes())
    need(sha(json.dumps(refs,separators=(',',':')).encode())=='9df1ad59a73e070b9e1b83e7f127640e940ac1399dfd09dc485f50f52ef48933','ledger subset')
    def get(k,external=None):
        oid=refs[k]
        if external is not None:b=base64.b64decode(external,validate=True)
        else:
            p=cache/oid
            need(p.is_file() and not p.is_symlink() and p.stat().st_size<LIMIT,'cache policy')
            b=p.read_bytes()
        need(len(b)<LIMIT and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid,'git')
        return b
    parts={n:get('R'+str(n)) for n in [337,341,344,346,357]}
    analysis,final,proto,seal,index=map(json.loads,parts.values())
    need(all(v['protocol_sha256']==sha(parts[344])for v in (analysis,final,seal,index)),'protocol')
    groups=[x for x in index['bundles'] if 'formal_v2_training--' in x['path']]
    groups.sort(key=lambda t:t['path'])
    meta=next(x for x in index['bundles'] if x['path'].endswith('formal_test_metadata.tar.xz'))
    decoded=unpack(meta,get('P8507'))
    scores=decoded['formal_v2_test/RESULT.json']
    heldout=decoded['formal_v2_test/test_data.npz']
    need(sha(scores)==analysis['evaluation_sha256']==final['evaluation_sha256'],'test record')
    score=json.loads(scores)
    need(sha(heldout)==score['test_artifact_sha256'] and sha(parts[346])==score['seal_sha256']==analysis['seal_sha256'],'seal')
    test=npz(heldout,True)
    sealed={v['name']:v for v in seal['rows']}
    rows={v['name']:v for v in score['rows']}
    need(len(groups)==len(sealed)==len(rows)==168 and sealed.keys()==rows.keys()==set(sum(proto['execution']['shards'].values(),[])),'roster')
    weights=json.loads((ROOT/'smallhcsn_q24.json').read_bytes())
    control=direct(test,weights)
    def arm(i,external=None):
        need(8508<=i<=8675,'range')
        raw=get('P'+str(i),external)
        m=groups[i-8508]
        blobs=unpack(m,raw)
        name=m['path'].split('--')[1].removesuffix('.tar.xz')
        z=sealed[name];row=rows[name]
        path='formal_v2_training/'+name+'/'
        checkpoint=blobs[path+'candidate.pt']
        need(sha(checkpoint)==z['candidate_sha256']==row['candidate_sha256'],'checkpoint')
        result=blobs[path+'RESULT.json']
        need(sha(result)==z['result_sha256'],'commit')
        r=json.loads(result)
        need(r['case']==z['case']==row['case'] and not r['test_read'],'candidate')
        need(sha(blobs[path+'HISTORY.json'])==r['history_sha256'],'history')
        need(r['candidate_sha256']==sha(checkpoint) and r['selected_step']==row['selected_step'],'selection')
        packed=blobs['formal_v2_test/'+name+'.npz']
        need(sha(packed)==row['predictions_sha256'],'scores')
        arrays=npz(packed)
        files=stores=pickle_count=0
        for k,data in zipped(checkpoint):
            files+=1
            if k.endswith('.pkl'):pickle_count+=1
            if re.search(r'/data/[0-9]+$',k):stores+=len(data)
        need(pickle_count==1,'archive envelope')
        metrics=[];peak=0.
        need(len(arrays)==4,'baselines')
        for key in ['raw_old_penalty','raw_same_penalty','standardized','selected']:
            stats=evaluate(arrays[key],test['y'],test['late'])
            declared=row['selected'] if key=='selected' else row['baselines'][key]
            for x,v in stats.items():
                err=abs(v-declared[x])
                peak=max(peak,err)
                need(err<1e-10,'metric')
            metrics.extend([round(128*stats['accuracy']),round(128*stats['pre_late_accuracy'])])
        c=r['case']
        return [i,c['width'],c['bank'],c['connection'],c['message'],c['train_n'],c['seed'],r['updates'],r['selected_step'],len(raw),files,stores,peak]+metrics
    return arm,control,final
def merge(rows,control,final):
    rows.sort(key=lambda r:r[0])
    need([r[0] for r in rows]==list(range(8508,8676)),'all 168')
    main=[r for r in rows if r[5]==64]
    need(len(main)==144,'factorial')
    def summary(rs):
        return dict(arms=len(rs),selected=mean(t[19] for t in rs)/128,initial_scaled=mean(t[17] for t in rs)/128,
             raw_same_penalty=mean(t[15] for t in rs)/128,raw_old_penalty=mean(t[13] for t in rs)/128,
             selected_pre=mean(t[20] for t in rs)/128,best_correct=max(t[19]for t in rs),threshold=sum(t[19]>=128*.85 for t in rs),
             selected_initial=sum(t[8]==0 for t in rs))
    def delta(seq):
        return dict(n=len(seq),mean=mean(seq)/128,min=min(seq)/128,max=max(seq)/128,
                    win=sum(x>0 for x in seq),tie=seq.count(0),loss=sum(x<0 for x in seq))
    def contrast(j,a,b):
        ab={}
        for r in main:
            if r[j] not in [a,b]:continue
            key=tuple(r[h] for h in range(1,7) if h!=j)
            d=ab.setdefault(key,{})
            need(r[j] not in d,'duplicate');d[r[j]]=r[19]
        return delta([d[a]-d[b] for d in ab.values()])
    groups={}
    for r in main:
        k=(r[1],r[2],r[3],r[4])
        groups.setdefault(k,[]).append(r)
    need(len(groups)==48 and len(final['grouped_main_factorial'])==48,'groups')
    for g in final['grouped_main_factorial']:
        arm=groups[g['width'],g['bank'],g['connection'],g['message']]
        need(len(arm)==3,'seeds')
        for key,j in [('selected_accuracy',19),('initial_scaled_accuracy',17),('pre_late_accuracy',20),('raw_same_penalty_accuracy',15),('raw_old_penalty_accuracy',13)]:
            need(abs(mean(t[j]for t in arm)/128-g[key]['mean'])<1e-14,'group summary')
    connection=contrast(3,'learned','fixed')
    need(abs(connection['mean']-final['connectivity_pair_descriptive_difference']['mean'])<1e-14,'connections')
    a=summary(rows)
    need(a['threshold']==final['quality_reached_rows'] and final['quality_threshold_accuracy']==.85,'success count')
    return dict(all=a,main=summary(main),direct=control,
        files=169,total_bytes=sum(r[9]for r in rows)+58800,zip_members=sum(t[10]for t in rows),
        opaque_torch_storage_bytes=sum(t[11]for t in rows),verified_groups=len(groups),
        max_metric_discrepancy=max(r[12]for r in rows),selected_steps=dict(sorted(Counter(r[8]for r in rows).items())),
        paired=dict(learned_minus_fixed=connection,full_minus_boundary=contrast(4,'full','boundary'),full_minus_flow=contrast(4,'full','flow'),
             selected_minus_standardized=delta([r[19]-r[17]for r in rows]),standardized_minus_raw_same=delta([r[17]-r[15]for r in rows])),
        profile={str(w):summary([r for r in main if r[1]==w]) for w in sorted(set(r[1]for r in main))},
        schema=['P1','width','bank','connection','message','n_train','seed','updates','selected_step','archive_bytes','checkpoint_zip_members',
            'storage_bytes','max_score_error','raw_old','raw_old_early','raw_same','raw_same_early','standardized','standardized_early','selected','selected_early'],
        rows=rows)
def main(argv):
    cache,mapping,target=map(Path,argv[1:])
    arm,direct_control,final=context(cache,mapping)
    if argv[0]=='--batch':
        data=json.load(sys.stdin)
        store(target,[arm(int(i),v) for i,v in data.items()])
        print('verified',len(data))
    elif argv[0]=='--merge':
        rows=[]
        for p in sorted((cache/'parts').glob('pft_*.json')):rows.extend(json.loads(p.read_bytes()))
        report=merge(rows,direct_control,final)
        store(target,report)
        print(json.dumps({k:v for k,v in report.items()if k not in ('schema','rows')}))
    else:
        need(argv[0]=='--full','mode')
        store(target,merge([arm(i)for i in range(8508,8676)],direct_control,final))
if __name__=='__main__':main(sys.argv[1:])
