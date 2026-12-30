#!/usr/bin/env python3
"""Offline byte checks and independent CPU recomputation for 101 historical NPZ/NPY artifacts.
Never imports archive code, loads pickle, extracts files, trains or downloads.
Pass the historical payload and machine-record indexes and the verified Git blob cache.
"""
import argparse, ast, collections, hashlib, io, json, math, re, zipfile
from pathlib import Path as P
import numpy as np

PAYLOADS='1b30c7835338e3761e8ce4dc7cbaf238c32bb4f2a6da34d77a8edb66467c2054'
RECORDS='4d11e43d637eb9e0018cc79a9e463d1c29b98b46f53bfd7a02ecdf96e4052981'
QUEUE='3171f1be543d18cce066378a767760b501feed74148b362d9dbd257adcb40f39'
heads=[418,457,454,455,456,398]+list(range(395,398))+list(range(392,395))+list(range(399,416))
heads += [1908, 819,825,827,826,818,817,2950]+list(range(820,825))
heads += list(range(2243,2249))
heads += [2914,2916,2921,2923,2928,2930,2935,2937,2915,2922,2929,2936]
heads += list(range(2842,2849))+list(range(2878,2881))+list(range(2911,2914))
heads += list(range(2773,2781))
heads += list(range(2759,2763))
heads += [2887,2888,2890,2892]+list(range(2907,2911))+list(range(2827,2831))+list(range(2881,2885))
# rank -> (scale, layers, width, stream manifest, act heads)
SIZES={457:('compact',6,192,1345,2935),454:('0.1B',24,1024,1318,2914),
       455:('0.5B',30,2048,1327,2921),456:('1B',38,2560,1336,2928)}
HOLDOUT={2759,2760,2761,2762}  # headers, shape, Git and CRC only, no values consumed
MAX_BYTES=32<<20
MAX_TOTAL=96<<20

def need(c,msg):
    if not c:raise ValueError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def read_index(path,digest):
    b=path.read_bytes()
    need(sha(b)==digest,'wrong index')
    return json.loads(b)
def git(cache,b):
    p=cache/b
    need(re.fullmatch('[0-9a-f]{40}',b) and not p.is_symlink() and p.is_file(),'object')
    need(0<p.stat().st_size<=MAX_BYTES,'object cap')
    x=p.read_bytes()
    h=hashlib.sha1(b'blob %d\0'%len(x))
    h.update(x)
    need(h.hexdigest()==b,'git identity')
    return x
def safe_npy(x,shape_only):
    need(x[:6]==b'\x93NUMPY' and x[6] in (1,2,3) and x[7]==0,'NPY')
    offset=10 if x[6]==1 else 12
    n=int.from_bytes(x[8:offset],'little')
    need(0<n<=2048 and len(x)>=offset+n and x[offset+n-1]==10,'header')
    s=x[offset:offset+n].decode('ascii')
    need(re.fullmatch(r'''[A-Za-z0-9_'":.,{}() \n<>=|]+''',s),'grammar')
    info=ast.literal_eval(s)
    need(type(info) is dict and set(info)=={'descr','shape','fortran_order'},'header keys')
    dt,sh,f=info['descr'],info['shape'],info['fortran_order']
    need(type(dt) is str and re.fullmatch(r'[|<>=](?:[iu][1248]|f[248]|b1|[US][1-9][0-9]{0,3})',dt),'dtype')
    d=np.dtype(dt)
    need(type(f)is bool and type(sh)is tuple and len(sh)<=8 and all(type(q)is int and 0<=q<=MAX_BYTES for q in sh),'dims')
    size=math.prod(sh)*d.itemsize
    need(offset+n+size==len(x) and not d.hasobject,'length')
    if shape_only:return [dt,sh,size],None
    a=np.frombuffer(x,dtype=d,offset=offset+n).reshape(sh,order='F'if f else'C')
    return [dt,sh,size],a
def arrays(x,is_npz,shape_only):
    if not is_npz:
        spec,a=safe_npy(x,shape_only)
        return [spec],{'arr':a}
    specs=[]; result={}
    with zipfile.ZipFile(io.BytesIO(x)) as z:
        files=z.infolist()
        need(0<len(files)<=512 and sum(t.file_size for t in files)<=MAX_BYTES,'NPZ cap')
        for t in files:
            need(re.fullmatch(r'[A-Za-z0-9_.-]{1,96}\.npy',t.filename) and t.filename[:-4] not in result and
                 t.compress_type in (0,8) and not t.flag_bits&1,'entry')
            with z.open(t) as f:
                data=f.read(t.file_size+1)
                need(len(data)==t.file_size and f.read(1)==b'','member length')
            spec,a=safe_npy(data,shape_only)
            specs.append(spec)
            result[t.filename[:-4]]=a
    return specs,result

def equivalent(a,b):
    return a.dtype==b.dtype and a.shape==b.shape and a.tobytes()==b.tobytes()
def norm(a):return float(np.linalg.norm(a.astype(np.float64)))
def linf(a):return float(np.max(np.abs(a)))
def stream(w,layers,width,manifest):
    # Direct row-block indexing, no d-by-d copy and no dense files. Recreate little-endian byte order.
    d=width
    phase=np.arange(d,dtype=np.int64)
    phase=np.where((phase*(17*phase+73))%199<99,1,-1).astype('<f4')
    book=w['book']; head=w['head']
    need(head.shape==(28,d+1) and book.shape==(4*d+1,) and book.dtype==head.dtype==np.dtype('<f4'),'head shape')
    need(int(w['version'])==1 and float(w['gain'])==.25,'runtime metadata')
    table=np.cos(np.arange(4*d,dtype=np.float64)*(math.pi/(2*d)))*math.sqrt(2/d)
    table[[d,3*d]]=0.
    expected=np.r_[table,1/math.sqrt(d)].astype('<f4')
    # Record any rounding differences. Expand exclusively from stored book.
    block_rows=128
    rows=[]; stream_digest=hashlib.sha256()
    def append(name,shape,blocks):
        h=hashlib.sha256()
        size=0
        for block in blocks:
            raw=memoryview(np.ascontiguousarray(block,dtype='<f4')).cast('B')
            size+=len(raw)
            h.update(raw)
            stream_digest.update(raw)
        need(size==4*math.prod(shape),'tensor extent')
        rows.append([name,shape,size//4,h.hexdigest()])
    def table_at(i,j):
        idx=((2*i+1)*j)%(4*d)
        return book[np.where(j==0,4*d,idx)]
    col=np.arange(d,dtype=np.int32)[None,:]
    def blocks(site,s):
        j=(col-31*s-3)%d
        col_sign=phase[(col+7*s)%d]
        for start in range(0,d,block_rows):
            r=col[:,:min(block_rows,d-start)].T+start
            i=(r-17*s-1)%d
            m=table_at(j,i) if site==3 else table_at(i,j)
            m*=phase[(r-13*s)%d]*col_sign
            m*=np.float32([.25,.125,.25,1.][site])
            yield m
    inp=table_at(col.T,col[:,:32])*phase[:,None]*np.float32(math.sqrt(d)/4)
    append('input',[d,32],[inp])
    for layer in range(layers):
        t=((col.ravel()+37*layer)%d+.5)/d
        for site in range(4):
            tag='block.%d.%d.'%(layer,site)
            append(tag+'W',[d,d],blocks(site,4*layer+site+1))
            b=4*t-2.5 if site==1 else .25-.5*t if site==2 else np.zeros(d)
            append(tag+'bias',[d],[b])
    append('head',[28,d+1],[head])
    count=sum(r[2] for r in rows)
    mismatches=[i for i,r in enumerate(rows) if i>=len(manifest['tensors']) or r!=manifest['tensors'][i]]
    digest=stream_digest.hexdigest()
    return dict(layers=layers,width=d,count=count,byte_count=4*count,sha256=digest,hash_ok=digest==manifest['sha256'],
                layout_ok=manifest['bytes']==count*4 and manifest['weights']==count and len(manifest['tensors'])==len(rows),
                tensors=len(rows),mismatched_indices=mismatches,book_values=book.size,head_values=head.size,
                table_max_abs=linf(book-expected),table_mismatches=int((book!=expected).sum()),
                head_numerical_rank=int(np.linalg.matrix_rank(head.astype(float))),gain=float(w['gain']))

def pft(w):
    meta=json.loads(w['metadata_utf8'].tobytes())['models']
    a,b,c,d=[w[k] for k in ('before_26','edited_26','freshness_27','timing_28')]
    rows=[4,8]
    need([x.shape for x in (a,b,c,d)]==[(11,4,k)for k in (26,26,27,28)],'PFT layout')
    m=meta['before_26']['original_manifest']
    need([m['roles'][i] for i in rows]==['Decision','ActionProposal'] and m['feature_names'][4]=='uncertainty','semantics')
    sources=[]
    for key in ('before_26','edited_26','freshness_27','timing_28'):
        f=io.BytesIO()
        np.save(f,w[key],allow_pickle=False)
        sources.append(sha(f.getvalue())==meta[key]['source_weights_file_sha256'])
    targets=np.zeros_like(a,dtype=bool); targets[rows,2,4]=True
    ideal=a.copy();ideal[targets]+=1.
    residual=b-ideal
    changed=(a!=b)
    diff=(a.view(np.uint64)!=b.view(np.uint64))
    x=np.zeros((11,4));x[rows,2]=2
    y=np.zeros((11,4));y[rows,1]=4
    return dict(source_npy_sha256_ok=sources,widths=[26,26,27,28],coefficients=[w.size for w in (a,b,c,d)],
                nonbitwise=int(diff.sum()),different=int(changed.sum()),offtarget=int(changed[~targets].sum()),
                drift_max_abs=linf(residual[~targets]),residual_max_abs=linf(residual),
                score_error_inf_per_input_inf=float(np.abs(residual).sum(axis=-1).max()),
                margin_sufficient=2.*float(np.abs(residual).sum(axis=-1).max()),
                targets_before=a[targets].tolist(),targets_after=b[targets].tolist(),
                prefix_bitwise=[equivalent(c[:,:,:26],b),equivalent(d[:,:,:27],c)],
                new_columns_exact=[equivalent(c[:,:,-1],x),equivalent(d[:,:,-1],y)],
                # Reproducible candidate patch preserving all untouched bytes
                exact_add_sha256_f64_le=sha(ideal.astype('<f8').tobytes()),
                exact_add_offtarget=int((a.view(np.uint64)!=ideal.view(np.uint64))[~targets].sum()))
def finite(w,state=None):
    rates=w['rates'];dt=w['duration'];obs=w['emission'];rewards=w['gross_utility']-w['cost'][:,None]
    disc=np.exp(-float(w['discount_rate'])*dt)
    need(rates.shape==(2,2) and dt.shape==(2,) and obs.shape==(2,2),'rates')
    gen=np.zeros((2,2,2));prob=np.zeros_like(gen);event=np.zeros((2,2,2,2));predict=np.zeros((2,2,5))
    for act,((a,b),t)in enumerate(zip(rates,dt)):
        rate=a+b
        gen[act]=[[-a,a],[b,-b]]
        f=-math.expm1(-rate*t)/rate if rate else t
        prob[act]=np.eye(2)+f*gen[act]
        event[act]=prob[act][None,:,:]*obs.T[:,None,:]
        for j in (0,1):
            # First hit: sum of two exponential waiting times from state 0; one from state 1.
            hit1=-math.expm1(-b*t)
            hit0=(1-(b*math.exp(-a*t)-a*math.exp(-b*t))/(b-a)) if b!=a else 1-(1+a*t)*math.exp(-a*t)
            count=b*(a*(t-f)/rate+j*f) if rate else 0.
            predict[act,j]=[prob[act,j,1],hit1 if j else hit0,count,*(prob[act,j]@obs)]
    errors={k:linf(w[k]-v)for k,v in (('generator',gen),('transition',prob),('reward',rewards),('discount',disc))}
    if state is not None:
        errors['event']=linf(state['event_weights']-event)
        errors['prediction']=linf(state['prediction_weights']-predict)
    values=np.zeros((1,2))
    keep_stop=bool(len(w['action_1'])==3)
    ok=True;counts=[]; maxe=0.
    for h in range(1,4):
        n=len(values)
        seq=[];acts=[];children=[]
        if keep_stop:
            seq.append([0.,0.]);acts.append(2);children.append([-1,-1])
        for k in (0,1):
            for i in range(n):
                for j in range(n):
                    # Independent reward recursion by posterior observation branch
                    seq.append(rewards[k]+disc[k]*(event[k,0]@values[i]+event[k,1]@values[j]))
                    acts.append(k);children.append([i,j])
        values=np.array(seq)
        maxe=max(maxe,linf(w['alpha_%d'%h]-values))
        counts.append(len(seq))
        ok=ok and np.array_equal(w['action_%d'%h],acts) and np.array_equal(w['children_%d'%h],children)
    errors['alpha']=maxe
    return dict(max_errors=errors,rows=counts,actions_children_exact=bool(ok),cost=w['cost'].tolist(),
                discount_rate=float(w['discount_rate']))
def finite_operators(a):
    protected=('rates','duration','emission','generator','transition','gross_utility')
    pairs=[(392,393),(393,394),(399,401),(410,411),(412,413)]
    edits=[]
    for i,j in pairs:
        if not {i,j}<=a.keys():continue
        x=a[i];y=a[j]
        # Independent finite grid, no tuning, near ties counted separately.
        p=np.arange(1001)/1000.
        weights=np.stack((1-p,p))
        def decide(z):
            s=z['alpha_3']@weights
            acts=z['action_3']
            by=np.array([s[acts==q].max(axis=0)for q in sorted(set(acts))])
            top=np.sort(by,axis=0)
            return by.argmax(axis=0),top[-1]-top[-2]
        (u,g),(v,h)=decide(x),decide(y)
        ties=np.minimum(g,h)<=1.e-12
        edits.append(dict(pair=[i,j],protected_exact=all(equivalent(x[r],y[r])for r in protected),
                          different_alpha=int(np.count_nonzero(x['alpha_3']!=y['alpha_3'])),
                          beliefs=len(p),ties_excluded=int(ties.sum()),strict_action_flips=int(((u!=v)&~ties).sum())))
    return dict(edits=edits,models={str(i):finite(a[i],a.get(i+1)if i in (399,402,404,406,408)else None)
                                  for i in (392,393,394,399,401,402,404,406,408,410,411,412,413) if i in a})
def csr(w,prefix):
    ptr=w[prefix+'_row_ptr']; col=w[prefix+'_columns'];val=w[prefix+'_values']
    need(len(ptr)>0 and ptr[0]==0 and np.all(np.diff(ptr)>=0) and ptr[-1]==len(col)==len(val)
         and len(ptr)<65536 and len(col)<1000000 and not (col<0).any(),'CSR')
    return [(col[int(l):int(r)],val[int(l):int(r)])for l,r in zip(ptr,ptr[1:])]
def sparse(a):
    out={}
    for i in (818,819,820,821,822,823,824,825):
        if i not in a:continue
        w=a[i]
        ands=csr(w,'and');ors=csr(w,'or')
        need((len(ands),len(ors))==(len(w['and_bias']),len(w['or_bias'])),'bias')
        out[str(i)]=dict(and_rows=len(ands),or_rows=len(ors),and_nnz=len(w['and_values']),or_nnz=len(w['or_values']),
                         or_max_index=int(max(w['or_columns'])),and_max_index=int(max(w['and_columns'])),
                         unit_abs_Q24=bool(np.all(np.abs(w['and_values'])==1<<24)and np.all(w['or_values']==1<<24)),
                         and_bias_unique=len(set(w['and_bias'])),or_bias_unique=len(set(w['or_bias'])))
    if {819,825,827}<=a.keys():
        par,new,patch=a[825],a[819],a[827]
        old_n=len(par['and_bias'])
        # OR consumes persistent state followed by activated AND units.
        n=len(par['or_bias'])
        old_cols=n+old_n
        Q=1<<24
        a0=csr(par,'and');a1=csr(new,'and');da=csr(patch,'and')
        b0=csr(par,'or');b1=csr(new,'or')
        def unpack(rows):
            return [(r,int(c),int(t)) for r,(cols,v)in enumerate(rows)for c,t in zip(cols,v)]
        links=sorted(zip(*[map(int,patch['or_'+k])for k in ('rows','columns','values')]))
        newlinks=sorted((r,c,t)for r,c,t in unpack(b1)if c>=old_cols)
        same_and=unpack(a0)==unpack(a1[:old_n]) and equivalent(par['and_bias'],new['and_bias'][:old_n])
        same_or=unpack(b0)==[(r,c,t)for r,c,t in unpack(b1)if c<old_cols] and equivalent(par['or_bias'],new['or_bias'])
        copied=unpack(a1[old_n:])==unpack(da)and equivalent(new['and_bias'][old_n:],patch['and_bias'])
        out['patch']=dict(and_prefix=same_and,or_prefix=same_or,new_rows=len(a1)-old_n,
                   new_edges=len(newlinks),and_patch=copied,
                   or_patch_absolute=links==newlinks,old_or_columns=old_cols,
                   new_and_arities=sorted(set(len(v)for _,v in da)),
                   distinct_new_or_rows=len(set(r for r,c,t in newlinks)),
                   new_and_units_linked_once=sorted(c for r,c,t in newlinks)==list(range(old_cols,n+len(a1))))
        info=out['patch']
        def fixed(i):
            columns,weights=da[i]
            return len(columns)==len(weights)==1 and weights[0]==Q and patch['and_bias'][i]==-Q//2
        bridge=sorted({int(c) for columns,_ in da for c in columns})
        def identity(rows,i):
            col,val=rows[i]
            return len(col)==1 and col[0]==i and val[0]==Q
        info.update(bridge_inputs=len(bridge),single_literal_positive_Q24=all(bool(fixed(j))for j in range(len(da))),
            no_incoming_to_bridge=all(bool(identity(rows,i)) for rows in (b0,b1)for i in bridge),
            persist_Q24=all(t==Q for r,c,t in unpack(b1))and bool(np.all(new['or_bias']==-Q//2)))
        # Independent exact truth-table check for a single active external input, on the first round.
        def direct(ands,ors,m,one):
            state=[int(j==one)for j in range(n)]
            def binary(rows,bias,x):
                return [int(int(b)+sum(x[int(c)]*int(w) for c,w in zip(cols,weights))>0)
                        for (cols,weights),b in zip(rows,bias)]
            h=binary(ands,m['and_bias'],state)
            return binary(ors,m['or_bias'],state+h)
        differences=[]
        for i in bridge:
            before=direct(a0,b0,par,i)
            after=direct(a1,b1,new,i)
            differences.append(sum(int(b!=h) for b,h in zip(before,after)))
        info.update(singletons_tested=len(differences),one_step_different=sum(v>0 for v in differences),
                    changed_outputs=sum(differences),influence_max=max(differences,default=0))
    return out

def heads_compare(a,i,j):
    w=a[i];x=a[j];cis=a.get(j+1);extra=a.get(j+2)
    base=w['head'][20:24]
    out=dict(base_matches_m0=equivalent(base,x['M0']),rows_changed_M1=int(np.any(base!=x['M1'],axis=1).sum()))
    if cis is not None:
        out.update(ci_rows=np.nonzero(np.any(cis['head']!=w['head'],axis=1))[0].tolist(),
              ci_other_fields_equal=all(equivalent(cis[k],w[k])for k in ('book','version','preset','gain')))
    states={}
    for m in ('M0','M1'):
        parent=x[m]
        for t in ('A0','A1'):
            key=m+t
            target=x[key]
            delta=target.astype(float)-parent
            result=dict(noop=equivalent(target,parent),norm=norm(delta),
                        changed=int(np.count_nonzero(delta)),rank64=int(np.linalg.matrix_rank(delta)))
            if extra is not None:
                for suffix in ('repaired','transfer'):
                    z=extra[suffix+'_'+key]
                    result[suffix+'_norm_vs_parent']=norm(z.astype(float)-parent)
                    result[suffix+'_norm_vs_nominal']=norm(z.astype(float)-target)
            states[key]=result
    out['states']=states
    return out
def dense_small(a):
    out={}
    for n in range(3):
        if not {395+n,2773+n}<=a.keys():continue
        params=a[395+n];archive=a[2773+n]
        x=archive['sampled_full_hidden'].astype(float)
        w=params['readout_weight'].astype(float); b=params['readout_bias'].astype(float)
        y=x@w.T+b
        stored=archive['full_outputs'].astype(float)
        # Compare first rows and dedicated two-sequence stream separately, never select the lower error.
        out[str(395+n)]=dict(sampled_values=y.size,matrix_shape=w.shape,
            versus_first_rows_max_abs=linf(y-stored[:len(x)]),
            versus_stream_max_abs=linf(y-archive['stream_outputs'].astype(float)),
            stream_first_discrepancy=linf(archive['stream_outputs'].astype(float)-stored[:len(x)]),
            reference_disagreements=int(np.count_nonzero(archive['reference_actions']!=archive['full_actions'])),
            lane_disagreements=int(np.count_nonzero(archive['lane_actions']!=archive['full_actions'])))
    return out
def sequential(a):
    out={}
    for q in (2911,2912,2913):
        if q not in a:continue
        x=a[q]
        counter={}
        for key in ('minimum','background','hidden_field','raw_field','history_table','frame_table'):
            ids=x[key+'_ids']
            row=dict(accepted=len(ids),unique=len(set(ids.tolist())),requests=len(x[key+'_status']))
            if key+'_weights' in x:
                row.update(delta_norm=norm(x[key+'_weights'].astype(float)-x['original']))
            counter[key]=row
        out[str(q)]=counter
    return out
def run():
    p=argparse.ArgumentParser()
    p.add_argument('--cache',type=P,required=True)
    p.add_argument('--payloads',type=P)
    p.add_argument('--records',type=P)
    p.add_argument('--write-queue',type=P)
    p.add_argument('--subset-index',type=P,help='Separate hand-verified rank to blob references, no full history claim')
    p.add_argument('--subset-sha256')
    p.add_argument('--skip-expanded',action='store_true')
    p.add_argument('--output',type=P)
    opt=p.parse_args()
    if opt.subset_index:
        q=read_index(opt.subset_index,opt.subset_sha256)
        ids={int(i):b for i,b in q['payloads'].items()}
        rec={int(i):b for i,b in q['records'].items()}
        need(set(ids)<=set(heads) and set(rec)<={1300,1318,1327,1336,1345},'subset ranks')
        origin=dict(subset_sha256=opt.subset_sha256)
    else:
        payload=read_index(opt.payloads,PAYLOADS)
        selected=[payload[i-1]for i in heads]
        need(len(set(r[1]for r in selected))==len(heads)==101 and sha(pack(selected))==QUEUE,'queue')
        if opt.write_queue:
            with opt.write_queue.open('xb')as f:f.write(pack(selected))
        if not opt.output:return
        ids={i:payload[i-1][1]for i in heads}
        rec={i:r[1] for i,r in enumerate(read_index(opt.records,RECORDS),1) if i in (1300,1318,1327,1336,1345)}
        origin=dict(payloads=PAYLOADS,records=RECORDS,queue=QUEUE)
    a={};index={};skipped=[];errors=[];bytes_total=0
    for i in heads:
        if i not in ids or not (opt.cache/ids[i]).is_file():
            skipped.append(i);continue
        try:
            buf=git(opt.cache,ids[i])
            specs,v=arrays(buf,buf.startswith(b'PK\x03\x04'),i in HOLDOUT)
            size=sum(x[2]for x in specs)
            bytes_total+=size
            need(bytes_total<=MAX_TOTAL,'total limit')
            finite_count=sum(int(np.count_nonzero(~np.isfinite(x)))for x in v.values()if x is not None and x.dtype.kind=='f')
            index[str(i)]=dict(oid=ids[i],sha256=sha(buf),size=len(buf),bytes_data=size,tensors=len(specs),
                   shape_only=i in HOLDOUT,specs_digest=sha(pack(specs)),nonfinite=finite_count if i not in HOLDOUT else None)
            if i not in HOLDOUT:a[i]=v
        except Exception as e:
            errors.append([i,type(e).__name__])
    def rec_json(j):
        if j not in rec or not (opt.cache/rec[j]).is_file():return None
        return json.loads(git(opt.cache,rec[j]))
    rel=rec_json(1300)
    scales={}
    for i,(name,l,d,r,j) in SIZES.items():
        if i not in a:continue
        m=rec_json(r)
        v=dict(rank=i,width=d,layers=l,manifest_rank=r,preset_match=str(a[i]['preset'])==name)
        if rel is not None:
            z=index[str(i)]
            v['release_ok']=rel['files'].get('results/'+name+'/weights.npz')==[z['size'],z['sha256']]
        if m and not opt.skip_expanded:
            v['stream']=stream(a[i],l,d,m)
        if j in a:v['edit']=heads_compare(a,i,j)
        scales[name]=v
    report=dict(version=2,source=origin,record_oids=rec,loaded=len(index),missing=skipped,errors=errors,
                index=index,bytes_stored=sum(v['size'] for v in index.values()),bytes_data=bytes_total,
                arrays=sum(v['tensors']for v in index.values()),scales=scales,
                pft=pft(a[418])if 418 in a else None,finite=finite_operators(a),sparse=sparse(a),
                dense_small=dense_small(a),sequential=sequential(a))
    data=pack(report)
    with opt.output.open('xb')as dst:dst.write(data)
    print('loaded',len(index),'skipped',len(skipped),'errors',errors,'sha256',sha(data))
if __name__=='__main__':run()
