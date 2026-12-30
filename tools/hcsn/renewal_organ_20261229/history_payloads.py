"""Offline HCSN artifact and split-file audit. No code imports from cache.
Default covers the fixed manifests, six named tensors and one two-part
transport trial. --partial skips unavailable part manifests and that trial.
--queues DIR optionally regenerates private retrieval queues.
"""
import argparse, ast, io, json, math, re, struct, zipfile, zlib
from collections import Counter,defaultdict
from hashlib import sha1,sha256
from pathlib import Path,PurePosixPath as P
import posixpath

INDEX='44a3ecfac653b3274fcc44116f5cdb81ae3567c289fe884399bec68d59479eed'
MAIN='620b9c3e343ba0789b642e8836b4357f446bddf74094cc4f26db48a47a7bb1b2'
RECORDS='4d11e43d637eb9e0018cc79a9e463d1c29b98b46f53bfd7a02ecdf96e4052981'
SMALL='287ade4fac8e721935d88d6f6ecde7d78b6aa814b58990ac1270e7a03dcd1adf'
OID=re.compile('[0-9a-f]{40}')
HEX=re.compile('[0-9a-f]{64}')
AVOID=re.compile(r'(?i)(?:^|[/_.-])(?:logs?|stdout|stderr|private|secrets?|passwords?|tokens?|devices?|personal|phone|android|crash|env|environment|credentials?|screenshots?)(?:[/_.-]|$)')
FAMILY=('model_hint','tensor_container','archive_shard','binary')
SIZES=('0.1B','0.5B','1B')
EXTS={'.npz','.npy','.bin','.zip','.gz'}
def need(b,msg):
    if not b:raise ValueError(msg)
def digest(x):return sha256(x).hexdigest()
def git(x):return sha1(b'blob %d\0'%len(x)+x).hexdigest()
def packed(x):return json.dumps(x,ensure_ascii=True,separators=(',',':'),sort_keys=True,allow_nan=False).encode()
def reader(p,h):
    b=p.read_bytes()
    need(digest(b)==h,'input identity')
    return json.loads(b)
def pathok(p):
    return not AVOID.search(p) and not P(p).is_absolute() and '..' not in P(p).parts

class Store:
    def __init__(self,d):
        self.d=d
        self.seen={}
    def raw(self,b):
        need(OID.fullmatch(b),'Git syntax')
        p=self.d/b
        need(p.is_file() and not p.is_symlink(),'object unavailable')
        x=p.read_bytes()
        need(git(x)==b,'Git bytes')
        self.seen[b]=digest(x)
        return x

def index(path):
    data={}
    h=sha256()
    for line in path.open('rb'):
        h.update(line)
        oid,cat,_,_,aliases=json.loads(line)
        if cat in FAMILY:
            data[oid]=(cat,aliases)
    need(h.hexdigest()==INDEX and len(data)==10603,'historical inventory')
    return data

def role(p):
    name=P(p).name
    if re.search(r'(?i)predictions?|features?|inputs?|batch[_-]indices|split[_-]sources|scores?|targets?|fisher|observations?|loss|logits|outputs?|trajectories|qualification|test[_-]data|probes?|metadata',name):
        return 'evaluation_hint'
    if re.search(r'(?i)safetensors|head[_-]?(?:edit|patch)|weights?|models?|checkpoint|parameters?|selected|(?:^|[_/.-])ckpt|(?:^|[_/.-])trained',p):
        return 'weight_hint'
    if re.search(r'(?i)states?|cold|writes?|snapshot|trace',name):return 'state_hint'
    return 'other'
def family(p):
    if p.lower().endswith('.bin.evidence.gz'):
        p=p[:-len('.evidence.gz')]
    n=P(p).name.lower()
    if re.search(r'\.(?:part[-_]?\d+|vol\d+)$',n): pat=r'(?i)\.(?:part[-_]?|vol)(\d+)$';cat='suffix'
    elif re.search(r'\d+\.(?:part|gzpart)$',n):pat=r'(\d+)\.(?:part|gzpart)$';cat='bare_part'
    elif re.fullmatch(r'\d+\.bin\.gz',n) and P(p).parent.name.lower().endswith('.parts'):
        pat=r'(\d+)\.bin\.gz$';cat='encoded_gzip'
    elif re.search(r'(?:^|\W|_)(?:part|chunk)[-_]?\d+\.',n):
        pat=r'(?i)(?:^|[/._-])(?:part|chunk)[-_]?(\d+)\.'
        cat='numbered_bin'if n.endswith('.bin')else'numbered_archive'
    elif re.fullmatch(r'(?:[\w-]*evidence|capsule)-\d+\.bin',n):
        pat=r'(?i)-(\d+)\.bin$';cat='numbered_bin'
    else:return None
    m=re.search(pat,n,re.I)
    need(m is not None,'part selector')
    a,b=m.span(1)
    return cat,p[:len(p)-len(n)+a]+'#'+p[len(p)-len(n)+b:],int(m[1])

def catalogue(data):
    small=[]
    queue=[]
    rows={}
    kinds=Counter()
    for oid,(cat,refs)in data.items():
        p,t=refs[0]
        if cat in FAMILY[:2] and any(x in p for x in ('/causal_safetensors_','/causal_hia_route_','/causal_motion_')):
            small.append([p,oid,0,t[0]])
        safe=[(p,t)for p,t in refs if pathok(p) and P(p).suffix.lower() not in ('.o','.so','.exe')]
        if safe:
            p,t=min(safe,key=lambda v:(role(v[0])!='weight_hint',len(v[0]),v[0]))
            queue.append([p,oid,0,t[0]])
        kinds[cat]+=1
    small.sort(key=lambda r:(not r[0].endswith('.safetensors'),not r[0].endswith('.npz'),'/causal_hia_route_'not in r[0],r[0]))
    need(digest(packed(small))==SMALL,'small retrieval order')
    first={b:i for i,(_,b,_,_)in enumerate(small)}
    queue.sort(key=lambda r:(first.get(r[1],99),role(r[0])!='weight_hint',
        FAMILY.index(data[r[1]][0]),r[0],r[1]))
    rank={r[1]:i for i,r in enumerate(queue,1)}
    for b in sorted(data.keys()-rank.keys()):rank[b]=len(rank)+1
    members=defaultdict(lambda:defaultdict(list))
    aliases={}; grouped=set()
    roles=defaultdict(Counter)
    count=Counter()
    for oid,(cat,refs)in data.items():
        cues={role(p) for p,_ in refs}
        cue=next(iter(cues)) if len(cues)==1 else 'conflicting_aliases'
        roles[cat][cue]+=1
        for p,tips in refs:
            count['path_object_pairs']+=1
            count['path_tip_occurrences']+=len(tips)
            part=family(p) if cat in FAMILY[2:] else None
            if part:
                label,f,i=part
                count['numbered_path_pairs']+=1
                grouped.add(oid)
                for tip in tips:members[(label,f)][tip].append((i,rank[oid]))
            for tip in tips:
                key=p,tip
                need(key not in aliases or aliases[key]==oid,'same-tip occupancy')
                aliases[key]=oid
    bycat=defaultdict(Counter)
    summary=[]
    for (cat,f),tips in sorted(members.items()):
        distinct=Counter(tuple(sorted(v))for v in tips.values())
        bycat[cat]['patterns']+=1
        for seq,multiplicity in sorted(distinct.items()):
            ids=[i for i,j in seq]
            m,M=min(ids),max(ids)
            gaps=M-m+1-len(set(ids))
            repeats=len(ids)-len(set(ids))
            c=bycat[cat]
            c['distinct_memberships']+=1
            c['tip_groups']+=multiplicity
            c['unknown_start']+=m>1
            c['internally_gapped']+=gaps>0
            c['repeated_ordinal']+=repeats>0
            c['single']+=len(ids)==1
            c['memberships']+=len(ids)
            summary.append([cat,digest(f.encode())[:16],multiplicity,m,M,gaps,repeats,
                            [j for _,j in seq] if gaps+repeats==0 else seq])
    return small,queue,aliases,rank,dict(index_size=len(data),category=kinds,roles=roles,
        queue_sha256=digest(packed(queue)),queue_size=len(queue),excluded_from_queue=len(data)-len(queue),
        ordinal_objects=len(grouped),counts=count,serial_groups=bycat,group_index=summary,
        rank_oid_order_sha256=digest(packed(sorted(data,key=rank.get))))

def parse_header(raw):
    need(raw[:6]==b'\x93NUMPY','NPY magic')
    version=raw[6]
    need(version in (1,2,3) and raw[7]==0,'NPY version')
    start=10 if version==1 else 12
    n=int.from_bytes(raw[8:start],'little')
    need(1<=n<=65536 and start+n<=len(raw) and raw[start+n-1]==10,'NPY header extent')
    # Restricted literal grammar only, no imports or object deserialization.
    header=raw[start:start+n].decode('utf8' if version==3 else 'latin1')
    need(not re.search(r'[^0-9A-Za-z_\'"<>=|:,.{}() \n]',header),'non-simple NPY header')
    h=ast.literal_eval(header)
    need(set(h)=={'descr','fortran_order','shape'} and type(h['fortran_order'])is bool and
         type(h['shape'])is tuple and len(h['shape'])<=32 and all(type(j)is int and 0<=j<1<<38 for j in h['shape']),
         'NPY metadata')
    m=re.fullmatch(r'([<>|=])([iubfUSVc])(\d+)',h['descr'])
    need(m and m[2]!='O','unsupported dtype')
    count=math.prod(h['shape'])
    data=raw[start+n:]
    unit=int(m[3])*(4 if m[2]=='U' else 1)
    need(unit>0 and count*unit==len(data),'shape/payload')
    return h['descr'],h['shape'],h['fortran_order'],data

def numeric(tag,data):
    code={'f2':'e','f4':'f','f8':'d','i1':'b','i2':'h','i4':'i','i8':'q','u1':'B','u2':'H',
        'u4':'I','u8':'Q','b1':'?'}.get(tag[1:])
    need(code is not None,'numeric type')
    return (x[0]for x in struct.iter_unpack(('>' if tag[0]=='>'else'<')+code,data))

def npz(x):
    with zipfile.ZipFile(io.BytesIO(x))as z:
        entries=z.infolist()
        need(len(entries)==len(set(m.filename for m in entries))<=4096 and
             sum(m.file_size for m in entries)<64*1024*1024,'bounded ZIP')
        out={}
        for e in entries:
            need(P(e.filename).suffix=='.npy' and not e.flag_bits&1 and not P(e.filename).is_absolute() and
                 '..'not in P(e.filename).parts,'NPZ structure')
            out[e.filename[:-4]]=parse_header(z.read(e))
        return out

def readout(raw):
    hsize=struct.unpack('<Q',raw[:8])[0]
    need(0<hsize<4096 and hsize%8==0,'safetensors header')
    h=json.loads(raw[8:8+hsize])
    v=h['hepta.cell.head'];n,w=v['shape']
    a=raw[8+hsize:]
    need(n==28 and w in (1026,2050,2562) and len(a)==4*n*w and raw==encode(a,w)
        and all(math.isfinite(x)for x in numeric('<f4',a)),'serialized head')
    return w,a
def encode(a,w):
    h=json.dumps({'hepta.cell.head':dict(dtype='F32',shape=[28,w],data_offsets=[0,len(a)])},
        separators=(',',':')).encode()
    h+=b' '*(-len(h)%8)
    return struct.pack('<Q',len(h))+h+a

def rejected(small,store,rr):
    out=[]
    for i in range(3):
        raw=store.raw(small[i][1])
        w,head=readout(raw)
        alt=npz(store.raw(small[i+3][1]))
        port,run=rr(15319+2*i),rr(15320+2*i)
        need(port['sha256']==digest(raw) and port['shape']==[28,w] and run['row']==24 and
            run['columns']==512 and port['executed_actions']==run['executed']==0,'readout source')
        rows=[head[i*4*w:(i+1)*4*w]for i in range(28)]
        need([r[-4:]for r in rows]==[struct.pack('<f',float(j==24)/16)for j in range(28)],'additional column')
        orig=b''.join(r[:-4]for r in rows)
        need(digest(encode(orig,w-1))==port['base']==run['base'],'removed column')
        rec=run['records']
        checks=[]
        for key in ('minimum','background'):
            dtype,shape,_,content=alt[key]
            need(dtype=='<f4' and shape==(512,),'alternate layout')
            changed=bytearray(orig)
            for j in range(512):
                t=4*(24*(w-1)+(w-2)*j//512)
                changed[t:t+4]=content[j*4:j*4+4]
            diff=[x-y for x,y in zip(numeric('<f4',changed),numeric('<f4',orig),strict=True)]
            l2=math.sqrt(sum(f*f for f in diff))
            claim=rec[key]
            need(digest(encode(changed,w-1))==claim['sha256'] and
                 sum(x!=0 for x in diff)==claim['changed']==512 and math.isclose(l2,claim['l2'],rel_tol=1e-13),
                 'alternate hash, norm and change count')
            checks.append(dict(changed=512,l2=l2,reported_mae=claim['mae'],over_base=claim['mae']/rec['base']['mae']))
        f=port['tests']['fresh']
        need(f['n']==1024 and f['active']==273 and f['cross_head_changes']==0,'fresh report')
        out.append(dict(shape=[28,w],bytes=len(raw),column_index=w-1,row_index=24,new_value=1/16,
            rejected=checks,reported_base_mae=rec['base']['mae'],
            reported_new_mae=port['tests']['known']['mae'],reported_fresh_max=f['max']))
    return out


def main_payloads(main,store):
    base={p:b for p,b,n in main}
    def md(p):return json.loads(store.raw(base[p]))
    ext_objects=defaultdict(set)
    ext_paths=Counter()
    sizes=Counter()
    npz_members=Counter()
    arrays={}
    nbytes=0
    invalid=[]
    npz_types=Counter()
    patches={}
    zip_summary=Counter()
    groups=defaultdict(list)
    for p,b,n in main:
        ext=P(p).suffix.lower()
        if ext not in EXTS or not pathok(p):continue
        groups[b].append(p)
        ext_paths[ext]+=1
        if b in ext_objects[ext]:continue
        ext_objects[ext].add(b)
        z=store.raw(b)
        need(len(z)==n,'main size')
        sizes[ext]+=n
        if ext=='.npy':
            a=parse_header(z)
            arrays[digest(z)]=a
        if ext=='.npz':
            try:parts=npz(z)
            except zipfile.BadZipFile:
                invalid.append(b)
                continue
            if set(parts)=={'old_weight','old_bias','weight','bias'}:
                label='readout_change'
                patches[b]=parts
            elif set(parts)=={'metadata','b','ready'}:label='state'
            elif 'fit_x' in parts and 'development_y'in parts:label='bench_inputs'
            elif set(parts) in ({'baseline','endpoint'},{'baseline','batch','stream','stream_covariance'}):label='readout_benchmark'
            else:label='other_measurements_or_mixed'
            npz_types[label]+=1
            npz_members.update([v[0]for v in parts.values()])
            nbytes+=sum(len(v[3])for v in parts.values())
        if ext=='.zip':
            with zipfile.ZipFile(io.BytesIO(z))as arc:
                seen=set()
                for k in arc.infolist():
                    zip_summary['members']+=1
                    zip_summary['declared_payload_bytes']+=k.file_size
                    zip_summary['encrypted']+=bool(k.flag_bits&1)
                    zip_summary['duplicate_names']+=k.filename in seen
                    seen.add(k.filename)
                    suffix=P(k.filename).suffix.lower()
                    if suffix in ('.pt','.pkl','.pth','.pickle','.npy','.npz','.safetensors'):
                        zip_summary[suffix]+=1
        if ext=='.gz':need(z.startswith(b'\x1f\x8b\x08') and len(z)>18,'gzip header')
    need(len(invalid)==3 and all(all(P(p).parent.name in ('bad_patch_candidate','bad_source_patch','corrupt_snapshot')
        for p in groups[b])for b in invalid),'corruption controls')
    checked=[]
    seen=set()
    manifests={}
    for p,b,n in sorted(main):
        if not p.endswith('/manifest.json')or not pathok(p):continue
        info=md(p)
        if not (isinstance(info,dict) and isinstance(info.get('tensors'),list)):continue
        tensors=info['tensors']
        manifests[P(p).parent.parent.name if P(p).parent.name=='checkpoint' else P(p).parent.name]=info
        computed=Counter()
        for t in tensors:
            content=bytearray()
            count=nonzero=0
            for c in t['chunks']:
                file=(P(p).parent/c['file']).as_posix()
                oid=base[file]
                tag,shape,order,body=arrays[c['sha256']]
                need(store.seen[oid]==c['sha256'] and not order and t['dtype']==tag and
                    math.prod(shape)==c['count'] and c['offset']==count and len(store.raw(oid))==c['file_bytes'],
                    'checkpoint storage')
                values=list(numeric(tag,body))
                nz=sum(v!=0 for v in values)
                need(nz==c['nonzero'] and all(map(math.isfinite,values)),'finite checkpoint')
                count+=len(values);nonzero+=nz
                computed['physical_bytes']+=c['file_bytes']
                computed['chunks']+=1
                content.extend(body)
                seen.add(oid)
            need(digest(content)==t['payload_sha256'] and t['numel']==math.prod(t['shape'])==count and
                nonzero==t['nonzero'],'logical tensor')
            key=t['category']+'_scalars'
            computed[key]+=count
            computed['nonzero_'+key]+=nonzero
            computed['materialized_scalars']+=count
        need(Counter(info['counts'])==computed,'checkpoint counts')
        checked.append(info['counts'])
    need(len(checked)==5 and seen==ext_objects['.npy'],'all NPY chunks bound')
    a,b=manifests['local_v1'],manifests['local_v2']
    stem='research/hcsn_foundation_20261227/'
    c=md(stem+'direct_stem/CONSTRUCTION_QUALIFICATION.json')['metrics']
    need(a['tensors']==b['tensors'] and {v['name']:v['payload_sha256']for v in a['tensors']}==
        c['smoke_parameter_payload_sha256'],'shared smoke payloads')
    compact=manifests['compact_checkpoint']
    roles=next(t for t in compact['tensors']if t['name']=='role_heads')
    w=arrays[roles['chunks'][0]['sha256']]
    need(roles['shape']==[7,14,14] and list(numeric(w[0],w[3]))==
        [int(i==j)for k in range(7)for i in range(14)for j in range(14)],'role initialization')
    report=md(stem+'direct_stem/construction_receipt.json')
    direct=[];fields=[]
    for i,name in enumerate(SIZES):
        grid=md(stem+'manifests/'+name+'.json')
        t=grid['counts'];ts=grid['tensors']
        chunks=[c for s in ts for c in s['chunks']]
        n=98*math.prod(grid['metadata']['grid'])
        need(n+1383==t['parameter_scalars']==sum(s['numel']for s in ts)
            and t['physical_bytes']==sum(c['file_bytes']for c in chunks) and t['chunks']==len(chunks),
            'dense grid count')
        reused=[c for c in chunks if c['sha256']in arrays]
        need(len(reused)==3 and sum(c['count']for c in reused)==1383 and all(
            any(u['payload_sha256']==s['payload_sha256'] and u['name']==s['name']for u in compact['tensors'])
            for s in ts[-3:]),'grid identity')
        fields.append(dict(parameters=n+1383,declared_chunks=len(chunks),reused=len(reused),
            bytes=t['physical_bytes'],unmatched_bytes=t['physical_bytes']-sum(c['file_bytes']for c in reused)))
        L,D=((24,1024),(30,2048),(38,2560))[i]
        r=report['models'][i+1]
        expected=4*L*D*(D+1)+61*D+28
        need(expected==r['counts']['parameter_scalars'] and 4*expected+128*r['counts']['chunks']==r['counts']['physical_bytes']
            and r['optimizer_steps']==r['model_forward_calls']==0,'direct construction report')
        pre=stem+'direct_stem/remote_evidence/qualification/'+name+'_cuda_artifacts/head_edit.'
        claim=md(pre+'json')
        parts=patches[base[pre+'npz']]
        need(claim['parent_manifest_sha256']==r['manifest_sha256'] and claim['head']=='ACT' and
            claim['arrays_sha256']==store.seen[base[pre+'npz']] and
            claim['shape']==[4,D] and parts['weight'][1]==(4,D),'direct ACT link')
        change=[]
        for k in ('weight','bias'):
            delta=[u-v for u,v in zip(numeric('<f4',parts[k][3]),numeric('<f4',parts['old_'+k][3]),strict=True)]
            need(all(map(math.isfinite,delta)),'ACT finite')
            change.append(sum(v!=0 for v in delta))
        direct.append(dict(declared=expected,declared_bytes=r['counts']['physical_bytes'],declared_chunks=r['counts']['chunks'],
            changed_ACT_weight_bias=change,archive_ACT_scalars=2*(4*D+4)))
    return dict(main_paths=ext_paths,unique_objects={k:len(v)for k,v in ext_objects.items()},unique_bytes=sizes,
        zip_directory_only=zip_summary,npz_types=npz_types,npz_member_types=npz_members,npz_array_bytes=nbytes,
        rejected_NPZ_objects=len(invalid),rejected_NPZ_paths=sum(len(groups[b])for b in invalid),
        verified_checkpoints={k:v['counts']for k,v in manifests.items()},smoke_payloads_bound=32,
        compact_identity_heads=7,declared_grid=fields,reported_renewal=direct)


def scientific(rr,store):
    trials=[]
    for j,key in ((1274,'q24_u64_le'),(1279,'q24_le_u64')):
        r=rr(j);w=r['weights']
        need(len(w)==151 and sum(w)==1<<24 and min(w)>=0 and
             r[key]==digest(b''.join(t.to_bytes(8,'little')for t in w)),'Theta integer array')
        trials.append(w)
    a,b=trials
    preds=rr(1271)
    weights=[r[k]['weights']for r in preds['rows']for k in ('positive','uniform','ridge')]
    need(all(len(w)==151 and sum(w)==1<<48 for w in weights),'Theta Q48 rows')
    historic=rr(1005)
    arts=historic['artifacts']
    ext={e['artifact']['sha256']:e['artifact']['bytes']for e in arts}
    need(len(ext)==historic['artifact_count']==18 and
        all(not e['quality_qualified_as_general_foundation']for e in arts),'historical trained models')
    c=rr(1118);g=rr(1119)
    cpu=c['checkpoint'];gpu=g['checkpoint']
    need(cpu['checkpoint_sha256']==rr(1031)['runtime_manifest']['checkpoint_sha256'] and
        ext[gpu['checkpoint_sha256']]==gpu['checkpoint_bytes'] and gpu['checkpoint_sha256']in str(rr(1006)),
        'latent artifacts')
    return dict(theta_Q24_rows=2,theta_Q24_distinct_columns=sum(x!=y for x,y in zip(a,b)),
        theta_Q24_L1=sum(abs(x-y)for x,y in zip(a,b)),theta_Q48_rows=len(weights),theta_Q48_entries=151*len(weights),
        trained_external_index=dict(artifacts=len(ext),bytes=sum(ext.values()),pending=len(historic['pending_artifacts']),
            content_matches_within_audit=len(set(ext)&set(store.seen.values()))),
        latent_checks=[dict(reported_parameters=t['parameters'],declared_bytes=t['checkpoint_bytes'],
            training_steps=t['training_steps'],updates_in_check=r['training_updates'],
            tested=r['test_evaluated'])for t,r in ((cpu,c),(gpu,g))])

def flat(v):
    k,s,f,x=v
    need(not f,'row-major storage')
    return list(numeric(k,x))

def head_scores(parameters,out,kind,scores):
    votes={}
    for split in ('fit','development'):
        n=128 if split=='fit'else 256
        suffix='_'+split+'_logits'
        for key in sorted(k for k in out if k.endswith(suffix)):
            arm=key[:-len(suffix)]
            if kind=='history':
                source=arm.split('_')[0]
                name=split+'_x' if source=='input'else source+'_'+split+'_history'
                mk,sk='mean_'+arm,'scale_'+arm
            else:
                source=arm.split('_')[0]if not arm.startswith('matched')else'reservoir'
                prefix=source if source=='reservoir'else source+('_joint'if '_joint_' in arm else'_initial')
                name=prefix+'_'+split+'_features'
                mk,sk=source+'_mean',source+'_scale'
            params=parameters['head_'+arm]
            col,classes=params[1];width=col-1
            need(classes==10 and out[key][1]==(n,classes),'scores format')
            mu,sigma,wt,truth,features=map(flat,(parameters[mk],parameters[sk],params,out[key],out[name]))
            span=len(features)//n
            need(span>=width==len(mu)==len(sigma)and span*n==len(features) and min(sigma)>0,'input features')
            err=0.;predictions=[]
            for i in range(n):
                X=features[span*(i+1)-width:span*(i+1)]
                X=[(x-m)/s for x,m,s in zip(X,mu,sigma)]+[1]
                row=[sum(v*wt[classes*j+k]for j,v in enumerate(X))for k in range(classes)]
                other=truth[i*classes:i*classes+classes]
                err=max(err,max(abs(a-b)for a,b in zip(row,other)))
                win=max(range(classes),key=row.__getitem__)
                need(win==max(range(classes),key=other.__getitem__),'argmax agreement')
                predictions.append(win)
            need(err<1e-9,'logit reconstruction')
            labels=flat(out[split+'_y'])
            need(len(labels)==n and all(0<=x<10 for x in labels),'class domain')
            key=kind+'.'+arm
            agg=scores.setdefault(key,dict(logits=0,max_abs=0.,rows=0,correct=0,correct_by_seed=[]))
            agg['max_abs']=max(agg['max_abs'],err)
            agg['logits']+=n*classes
            if split=='development':
                agg['rows']+=n
                value=sum(x==y for x,y in zip(labels,predictions))
                agg['correct']+=value
                agg['correct_by_seed'].append(value)
                votes[arm]=[x==y for x,y in zip(labels,predictions)]
    return votes

def nested(main,store):
    scores={}
    counts=Counter()
    all_npz=set()
    shared_development=set()
    paired=defaultdict(Counter)
    standalone={b for p,b,n in main if p.endswith('.npz')}
    for p,b,n in sorted(main):
        if not p.endswith('.zip')or not pathok(p):continue
        pool={}
        with zipfile.ZipFile(io.BytesIO(store.raw(b)))as arc:
            for e in arc.infolist():
                if not e.filename.endswith('.npz') or not pathok(e.filename):continue
                need(e.file_size<=8*1024*1024 and counts['bytes']<32*1024*1024,'nested budget')
                content=arc.read(e)
                counts['bytes']+=len(content)
                counts['npz']+=1
                all_npz.add(git(content))
                try:members=npz(content)
                except zipfile.BadZipFile:
                    need(P(e.filename).parent.name in ('bad_patch_candidate','bad_source_patch','corrupt_snapshot'),
                         'unexpected nested CRC')
                    counts['inner_crc_failures']+=1
                    continue
                counts['arrays']+=len(members)
                name=P(e.filename).name
                if name in ('PARAMETERS.npz','OUTPUTS.npz'):
                    need(name not in pool,'paired bundles')
                    pool[name]=members
        if pool:
            name=P(p).name
            kind=next(c for pre,c in [('HISTORY_SEED_','history'),('PHASE_HEAD_REFIT_SEED_','refit'),
                ('PHASE_SEED_','phase'),('SEED_','pilot')]if name.startswith(pre))
            counts[kind]+=1
            out=pool['OUTPUTS.npz']
            shared_development.add((digest(out['development_ids'][3]),digest(out['development_y'][3])))
            votes=head_scores(pool['PARAMETERS.npz'],out,kind,scores)
            if kind=='history':
                history=votes['hcsn_history48']
                for name,v in votes.items():
                    if name=='hcsn_history48':continue
                    paired[name]['wins']+=sum(u and not w for u,w in zip(history,v))
                    paired[name]['losses']+=sum(w and not u for u,w in zip(history,v))
                    paired[name]['ties']+=sum(w==u for u,w in zip(history,v))
    counts['unique_npz']=len(all_npz)
    counts['unique_npz_overlapping_standalone']=len(all_npz&standalone)
    need(counts['npz']==152 and len(scores)==17 and all(v['rows']==1280 for v in scores.values()),'paired workload')
    return dict(counts=counts,heads=scores,unique_development_id_label_sets=len(shared_development),history_vs=paired,total_logits=sum(v['logits']for v in scores.values()),
        max_absolute=max(v['max_abs']for v in scores.values()))

def recover(items,store,total,sha,oid):
    need(total<2**21 and 0<len(items)<=8,'trial size')
    built=bytearray()
    read=0
    for item in items:
        blob=store.raw(item['git_blob_sha1'])
        need(len(blob)==item['encoded_bytes'] and digest(blob)==item['encoded_sha256'],'trial encoded')
        need(item['encoding']=='gzip-single-member' and 0<item['decoded_bytes']<=2**20,'trial codec')
        decoder=zlib.decompressobj(zlib.MAX_WBITS+16)
        data=decoder.decompress(blob,item['decoded_bytes']+1)
        need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail and
             len(data)==item['decoded_bytes'] and item['offset']==len(built) and digest(data)==item['decoded_sha256'],
             'trial gzip transport')
        read+=len(blob);built.extend(data)
    need(len(built)==total and digest(built)==sha and git(built)==oid,'trial original')
    return dict(parts=len(items),encoded_bytes=read,decoded_bytes=total,
        member_verified=True,original_sha256_matched=True,original_git_matched=True)

def declared(records,rr,store,aliases,rank,partial,all_light,groups):
    rows=[]
    missing=[]
    types=defaultdict(Counter)
    rejected=[]
    sample={}
    trial=[]
    extra=[]
    checks=[]
    light=[]
    group_ids={tuple(g[-1]) for g in groups if not (g[5] or g[6])}
    for j,(path,key,_,tip)in enumerate(records,1):
        if not path.endswith('.parts.json'):continue
        if partial and not (store.d/key).is_file():
            missing.append(j)
            continue
        need(pathok(path),'disallowed part manifest')
        p=rr(j)
        g=p.get('original',p)
        parts=g.get('parts',g.get('ordered_parts',[]))
        mode='original' if 'original'in p else 'ordered' if 'ordered_parts'in p else 'gzip'
        total=g['archive_bytes']if mode=='ordered'else g['bytes']
        whole=g['archive_sha256']if mode=='ordered'else g['sha256']
        need(parts and HEX.fullmatch(whole),'manifest identity')
        ids=[];sizes=[];off=0;encoded=0;mismatch=0
        for i,part in enumerate(parts):
            n=part.get('decoded_bytes',part.get('bytes'))
            if mode=='gzip':
                need(part['index']==i and HEX.fullmatch(part['encoded_sha256']) and HEX.fullmatch(part['decoded_sha256'])
                    and part['encoding']=='gzip-single-member','compressed part binding')
                encoded+=part['encoded_bytes']
            else:
                need(HEX.fullmatch(part['sha256']),'part digest')
                encoded+=n
            need(n>0 and part['offset']==off,'offsets')
            off+=n
            name=part['path']
            match={aliases[k,tip]for k in (name,posixpath.normpath(posixpath.join(posixpath.dirname(path),name)))
                   if (k,tip)in aliases}
            declared=part.get('git_blob_sha1',part.get('oid'))
            if len(match)!=1:
                mismatch+=1;ids.append(0)
            else:
                b=next(iter(match))
                if declared and b!=declared:mismatch+=1
                ids.append(rank[b])
            sizes.append(part.get('encoded_bytes',n))
        need(off==total,'reassembled counts')
        c=types[mode]
        c['manifests']+=1
        c['parts']+=len(parts)
        c['decoded_bytes']+=total
        c['encoded_bytes']+=encoded
        c['paths_matched']+=sum(v!=0 for v in ids)
        c['path_or_git_mismatch']+=mismatch
        if mode!='ordered':c['git_ids_declared']+=len(parts)
        if mismatch:rejected.append(j)
        rows.append([j,mode,total,encoded,mismatch,ids,sizes])
        need(tuple(ids) in group_ids,'declared split vs grouped members')
        if mode=='gzip' and encoded<=65000 and j!=9880:
            extra.append((encoded,j,[[q['path'],q['git_blob_sha1'],q['encoded_bytes'],tip]for q in parts]))
            if all_light:
                checks.append([j,recover(parts,store,total,whole,g['source_git_blob_sha1'])])
        if j==9880:
            need(not mismatch,'trial exact mapping')
            trial=[[q['path'],q['git_blob_sha1'],q['encoded_bytes'],tip]for q in parts]
            if not partial or all((store.d/q[1]).is_file()for q in trial):
                sample=recover(parts,store,total,whole,g['source_git_blob_sha1'])
    need(len(rows)+len(missing)==92,'all manifest paths')
    for _,j,inc in sorted(extra):light.extend(inc)
    return trial,light,dict(extra_recovery=checks,manifest_counts=types,manifest_rows=rows,outstanding=missing,
        ambiguous_or_missing=rejected,single_recovery_trial=sample)

def extra_sources(queue,store,rr,use):
    head=rr(1041)
    patch=rr(1077)
    ledger=rr(1090)
    stage=rr(1091)
    candidates=[]
    linked=[]
    lag_selection=rr(1046)
    lag_report=rr(1045)
    plan=rr(1098)
    earlier=rr(1068)
    def identity(i):return store.seen[rr.keys_by_rank[i]]
    need(lag_selection['parent_plan_sha256']==identity(1068) and lag_report['selection_sha256']==identity(1046)
        and all(lag_selection[k]==plan[k]==earlier[k]for k in ('dataset_sha256','normalization_digest'))
        and all(plan['partitions'][part]['sha256']==earlier['partitions'][part]['sha256']for part in ('train','development')),
        'lag baseline binding')
    block_summary=[]
    for j in (1092,1093):
        chunks=rr(j)
        sel=rr(j+12)
        need(chunks['complete'] and chunks['plan_sha256']==sel['plan_sha256']==identity(1098) and
            sel['feature_index_sha256']==identity(j)and sel['normalization_digest']==plan['normalization_digest'],
            'feature block ledger')
        cc=chunks['chunks']
        for split in ('train','development'):
            part=[x for x in cc if x['partition']==split]
            offset=0
            for x in part:
                need(x['start']==offset and x['stop']>offset and HEX.fullmatch(x['sha256']),'coverage of latent blocks')
                offset=x['stop']
            need(offset==plan['partitions'][split]['windows'],'latent block windows')
        block_summary.append(dict(blocks=len(cc),bytes=sum(t['bytes']for t in cc)))
    for i in (2784,979,980,1198):
        p,b,_,tip=queue[i-1]
        name=P(p).name
        if i==2784:
            c=head['files'][p]
        elif i==1198:
            c=rr(31)[name]
        else:
            c=next(s for s in patch['files'] if P(s['path']).name==name)
            other=next(s for s in ledger['files'] if P(s['path']).name==name)
            need(c['sha256']==other['sha256'] and c['bytes']==other['bytes'],'two patch manifests')
        candidates.append([p,b,c['bytes'],tip])
        if not use:continue
        v=store.raw(b)
        need(len(v)==c['bytes'] and digest(v)==c['sha256'],'adjacent heads')
        if i==1198:
            with zipfile.ZipFile(io.BytesIO(v))as z:
                entries=z.infolist()
                linked.append(dict(rank=i,bytes=len(v),members=len(entries),
                    pickle_or_torch_suffix=sum(P(t.filename).suffix in {'.pt','.pth','.pickle','.pkl'}for t in entries)))
        else:
            arrays=npz(v)
            selection=arrays['selection_sha256']
            need(selection[:3]==('<U64',(),False)and selection[3].decode('utf-32-le')==identity({2784:1046,979:1104,980:1105}[i]),
                'selected parameters')
            width=17 if i==2784 else 2048
            actual=4*(width+1)
            need(arrays['weight'][1]==(4,width) and arrays['bias'][1]==(4,),'readout dimensions')
            if i==2784:
                need(head['learned_head_parameters']==lag_report['parameters']==lag_selection['selected_parameters']==actual
                    and flat(arrays['offsets'])==[1],'lag shape')
            else:
                arm='all' if i==979 else 'initial_body'
                material=stage['materializations'][arm]
                need(material['changes']==rr(1095 if i==979 else 1096)['changes'],'stored changes')
            for name in ('weight','bias'):
                dtype,shape,fort,buf=arrays[name]
                need(dtype=='<f4' and all(map(math.isfinite,numeric(dtype,buf))),'finite head')
                if i!=2784:
                    if fort:
                        need(len(shape)==2,'column-major weight')
                        buf=b''.join(buf[4*j:4*j+4]for u in range(4)for j in range(u,4*width,4))
                    change=material['changes']['heads.prediction.'+name]
                    prefix=json.dumps(dict(shape=list(shape),dtype='torch.float32'),sort_keys=True).encode()
                    need(change['after_sha256']==digest(prefix+buf) and change['elements']==math.prod(shape),'materialized head')
            linked.append(dict(rank=i,bytes=len(v),arrays=len(arrays),parameters=actual,weight_fortran=arrays['weight'][2],
                projected_tensor_digests=0 if i==2784 else 2))
    metrics=stage['development_metrics']
    actual=metrics['all_residual']
    against={name:{k:actual[k]/metrics[name][k]-1 for k in ('mse','mae','raw_mse')}for name in
        ('initial_body_residual','raw_input8','persistence')}
    need(stage['actual_parameters']==503599113 and actual['transition_rows']==3105 and actual['components']==12420,
         'trained head workload')
    lag=lag_report['metrics']['development']
    need(lag['transition_rows']==3105 and lag['components']==12420 and not lag_report['external_test_used'] and
        lag_report['candidate_protocol_proposed_after_earlier_100m_development_findings'],'exploratory baseline')
    comparison={k:lag[k]/actual[k]-1 for k in ('mse','mae','raw_mse')}
    return candidates,dict(queue_sha256=digest(packed(candidates)),loaded=linked,
        reported_lag_mse=lag['mse'],reported_all_residual_mse=actual['mse'],relative_reported_lag_to_all=comparison,
        reported_feature_blocks=block_summary,development_windows=plan['partitions']['development']['windows'],
        distinct_timestamp_pairs=plan['partitions']['development']['unique_timestamp_pairs'],
        trained_head_report_relative_loss=against,declared_total=sum(t[2]for t in candidates))

def cases():
    checks=0
    v=struct.pack('<f',.0625)
    h=b"{'descr': '<f4', 'fortran_order': False, 'shape': (1,), }"+b' '*60+b'\n'
    src=b'\x93NUMPY\x01\x00'+struct.pack('<H',len(h))+h+v
    need(parse_header(src)[3]==v,'tiny array')
    for damaged in (src[:-1],src.replace(b'<f4',b'|O4'),src.replace(b'(1,)',b'(2,)'),src[:10]):
        try:parse_header(damaged)
        except (ValueError,IndexError):checks+=1
        else:raise ValueError('invalid array accepted')
    for p,i in [('archive.part009',9),('folder/part-073.tar.xz.part',73),('folder/002.part',2),
              ('folder/a.parts/00023.bin.gz',23),('host.part-001.gzpart',1),('f.vol04',4),('file.part001.tar.gz',1)]:
        need(family(p)[2]==i,'ordinal controls')
        checks+=1
    return checks

def run(a):
    data=index(a.index)
    main=reader(a.main,MAIN)
    records=reader(a.records,RECORDS)
    store=Store(a.cache)
    def rr(i):
        p,b,_,_=records[i-1]
        need(pathok(p),'record filter')
        return json.loads(store.raw(b))
    rr.keys_by_rank={j:r[1]for j,r in enumerate(records,1)}
    small,queue,aliases,rank,inventory=catalogue(data)
    trial,light,decl=declared(records,rr,store,aliases,rank,a.partial,a.transport_light,inventory['group_index'])
    nearby,extras=extra_sources(queue,store,rr,a.related_heads)
    if a.queues:
        a.queues.mkdir(parents=True,exist_ok=True)
        for name,v in [('small_tensors',small),('related_heads',nearby),('trial_shards',trial),('transport_light',light),('payloads',queue)]:
            if v:(a.queues/('pending_hcsn_'+name+'.json')).write_bytes(packed(v))
    direct=main_payloads(main,store)
    bundles=nested(main,store)
    edits=rejected(small,store,rr)
    related=scientific(rr,store)
    scanned_ids=set(store.seen)&data.keys()
    output=dict(schema=1,index_sha256=INDEX,main_sha256=MAIN,record_queue_sha256=RECORDS,
        scanner_sha256=digest(Path(__file__).read_bytes()),controls=cases(),
        all_checked_objects=len(store.seen),ordered_git_sha256_sha256=digest(packed(sorted(store.seen.items()))),
        historical_payloads_checked=len(scanned_ids),historical_payload_ranks=sorted(rank[k]for k in scanned_ids),
        inventory=inventory,transport=decl,main_objects=direct,inner_npz=bundles,adjacent_heads=extras,
        causal_safetensors=edits,linked_evidence=related)
    content=packed(output)+b'\n'
    need(len(content)<220000,'compact index')
    a.output.write_bytes(content)
    print(json.dumps(dict(bytes=len(content),sha256=digest(content),objects=len(store.seen),
        manifests=len(decl['manifest_rows']),missing=len(decl['outstanding']))))

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('index','main','records','cache','output'):ap.add_argument(name,type=Path)
    ap.add_argument('--partial',action='store_true')
    ap.add_argument('--transport-light',action='store_true')
    ap.add_argument('--related-heads',action='store_true')
    ap.add_argument('--queues',type=Path)
    run(ap.parse_args())
