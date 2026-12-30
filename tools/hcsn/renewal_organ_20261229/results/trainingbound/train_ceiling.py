"""TRAIN-only address ceiling. The controller is run before any labels are scored."""
import sys,os,tempfile,json,hashlib,itertools
from pathlib import Path
from collections import namedtuple,defaultdict,Counter
HERE=Path(__file__).resolve().parent
TRAIN='4abd2bc218ff1486b77652088b7ae5142ce15ef94c222a1ecb9cf861f9d7334c'
PINS={"core_small.py": "571a0e8c50446892df68325a2208d1962fdec2da653b3ee0d224990dd7985da1", "eventfield_build.py": "451c9ad2fe18ba701ffc76d13b54c6793446eaeb69bc380bb816ba53ccdfef7b", "eventfield_native.py": "8eb88a3b6b84d733a541a887ff248377e9dc1d5978801f34a1ad09b9cd93a61a", "lexical_projection.py": "5c872e5d1f6f06c1833d7c86643119f57069f8d63872214ec958cc9b80e608dc", "mq_synapse.py": "0fdc9e515acfd043ab09ac510059df23e4ae96313dab3024bc6594626d32ff41", "process_diagnose.py": "f54673657f544851cfea4ea2147e0dcd8d6e788c2d7512c2036049cb18baa42a", "process_field.py": "c6206a3daa119db726db855db39c88ed558778a46e01ceed94afa6424f3632c5", "process_online.py": "4b22fad5b96c58e7135257c18d91755839383f1005185a8ceb6b295f667e7a02", "process_readout.py": "bb9c584589f3b31ae178eae902a37acd808b7af7c4a4bb715a9ecc0bee603e71", "process_search.py": "d0be3c3715f22a34f1837714cbc0042a5e5282eaff6e19eb8dedc68d377fb496", "process_tracker.py": "feb0ec1873eb04dffd809b288f91b96a3445cae907bf5cdc120f9c7369948d0f", "process_variants.py": "c330513b0c0a596df196d781acab02b915e9a62f62724f8ba1de702c99588ad5", "story_blind.py": "e033606e736760af641f4097dc1571a2dde59cccdb4632186576e03f40050b2a", "story_cell.py": "364e34b45c157390b7a4804b13453de42b9ccdd0c1c168f88ff7620d2025ec40", "story_organ.py": "be88ebf2466a78fb6b29bfc73266119a226a2c69099e2ae07f434999a6da7269", "story_scene.py": "2bbb5df9312decc6667d88bb6877fb08f019441a52e4897fab435964eb7c8ff0", "story_self.py": "7e72f75038682656550838ea4456f361df742f402ac7c61c74ca95f6331be04b", "story_weights.py": "81cb78131249a0fbd65a1c1a821272487dd004cca4455de3056b366f83a4ff52", "story_admitted.json": "1285074ffedf516e216d8ea950ac8f1d67f91fa781300e1054917f108f2cc582", "lexical_head.json": "ef004a07432382da2a611a1abd567219f83782cebd816dacee8cf0a4e206a781", "eventfield.b64": "8c0e1fe4a61828aa8344f3ee21f577db79f00675fd9cc2e37d019616e7d786ee", "process_readout.json": "9c08ea931e4ad0a9ce990460317c9d0b227d78f1eb790d6828f083b3dff9ddae"}
K=5
LOCAL={2093,2156,2158}
def digest(b):return hashlib.sha256(b).hexdigest()
def check(c):
    if not c:raise ValueError('invariant')
def norm(s):return ' '.join(s.casefold().split())
def state(s):return s if s in ('-','?')else '@'
Row=namedtuple('Row','group fold entity t addr short long age typ prefix loc span allow')
def visible(para,p,tokens,singular):
    """Location list is from parser lexical candidates; broad span set is a separate relaxation."""
    records=[((),frozenset())]
    locations={}
    spans=set()
    for line in para:
        for _,_,_,candidate,_ in p.sentence(line)[4]:
            name=norm(candidate)
            if name:locations[name]=None
        words=[]
        for w in tokens(line):
            if w in ('.',',',';',':'):
                words=[]
                continue
            words.append(w)
            for size in range(1,min(3,len(words))+1):
                part=words[-size:]
                spans.add(' '.join(part))
                spans.add(' '.join([*part[:-1],singular(part[-1])]))
        records.append((tuple(reversed(locations)),frozenset(spans)))
    return records

def build(root,data):
    if not __debug__:raise RuntimeError('no -O')
    os.environ['TMPDIR']=tempfile.tempdir=str(HERE)
    for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[key]='1'
    for name,pin in PINS.items():check(digest((root/name).read_bytes())==pin)
    b=data.read_bytes()
    check(digest(b)==TRAIN)
    records=[json.loads(s)for s in b.splitlines()]
    assert all(set(r)=={'states','participants','sentence_texts'}for r in records)
    labels=[r.pop('states')for r in records]
    sys.path.insert(0,str(root))
    import process_variants as pv
    from process_field import singular,tokens
    from process_readout import bits,Gate
    parent,p,e=pv.start(root/'story_admitted.json',root/'lexical_head.json',root/'eventfield.b64')
    models,rec,checks=pv.build(parent,p,e)
    assert set(map(int,rec['need']))>=LOCAL
    assert isinstance(models['retro'],Gate) and not models['old'].retro and models['retro'].retro
    # Hold out all entities in a paragraph, also group exact normalized duplicates.
    signatures=[tuple(norm(s)for s in z['sentence_texts'])for z in records]
    def block_hash(x):return digest(('process-ceiling/train/v1/'+json.dumps(x,ensure_ascii=False)).encode())
    groups={s:j for j,s in enumerate(sorted(set(signatures),key=block_hash))}
    rows=[[],[]]
    init=[[],[]]
    entity=-1
    for di,z in enumerate(records):
        para=tuple(z['sentence_texts'])
        g=groups[signatures[di]]
        candidates=visible(para,p,tokens,singular)
        for i,name in enumerate(z['participants']):
            entity+=1
            seq=p.extract(para,name)
            short=models['short'].track(para,name)
            v=tuple(norm(v)for v in short)
            for retro in (False,True):
                gate=models['retro' if retro else 'old']
                raw=gate.raw.track(para,name)
                if not retro:assert raw==models['raw'].track(para,name)
                addr=tuple(bits(seq,raw,retro))
                chosen=gate.track(para,name)
                assert chosen==[b if gate.values[k]>0 else a for a,b,k in zip(short,raw,addr,strict=True)]
                if not retro:
                    assert chosen==short
                    assert models['localgate'].track(para,name)==[b if k in LOCAL else a for a,b,k in zip(short,raw,addr,strict=True)]
                last=None
                for t,(k,u,y)in enumerate(zip(addr,v,map(norm,raw),strict=True)):
                    if not retro and u!=y:assert pv.necessary(k)
                    if t and seq[t-1] and not seq[t-1][0]:last=t
                    age=min(5,t-last) if last is not None else -1
                    loc,span=candidates[-1 if retro else t]
                    # Exact string information upper bound, never used to fit a routing action.
                    prefix=(para if retro else para[:t],name,t)
                    r=Row(g,g%K,entity,t,k,u,y,age,(state(u),state(y)),prefix,loc,span,gate.values[k]>0)
                    (rows[retro]if t else init[retro]).append((r,di,i))
    # Attach training labels for diagnostics only after both complete trajectories are frozen.
    def connect(arr):
        return [(r,norm(labels[d][i][r.t]))for r,d,i in arr]
    return [connect(x)for x in rows],[connect(x)for x in init],dict(
        paragraphs=len(records),groups=len(groups),tracks=entity+1,
        fold_groups=dict(Counter(g%K for g in groups.values())),
        native_calls=e.calls,native_events=e.rows,
        grid_checks=checks)

def bank():
    return defaultdict(Counter)
def actions(r,extended=False):
    yield 'S',r.short
    yield 'L',r.long
    if extended:
        yield 'A','-'
        yield 'B','?'
        for j,name in enumerate(r.loc):
            yield f'R{j:04d}',name
            yield 'X'+name,name

def tally(rows,extended=False):
    # Sparse score differences. Unavailable actions fall back to S.
    t=bank()
    for r,y in rows:
        for a,v in actions(r,extended):
            if v==r.short or (v!=y and r.short!=y):continue
            t[r.addr][(a,1 if v==y else -1)]+=1
    return t
def merge(banks):
    t=bank()
    for z in banks:
        for k,counts in z.items():t[k].update(counts)
    return t
def pick(c,strict=False,charge=1):
    # On exact net tie prefer the least loss, then parent, then the route ID.
    candidates=[(0,0,False,'S')]
    for a,d in c:
        if d!=1:continue
        g,l=c[a,1],c[a,-1]
        if strict and l:continue
        candidates.append((charge*l-g,l,True,a))
    return min(candidates)[3]
def compare(rows,policy):
    stats=Counter(rows=0,changed=0,gain=0,loss=0,correct=0)
    blocks=Counter()
    for r,y in rows:
        v=policy(r)
        b=r.short==y
        a=v==y
        stats.update(dict(rows=1,changed=v!=r.short,gain=a and not b,loss=b and not a,correct=a))
        blocks[r.group]+=a-b
    stats.update(dict(up=sum(v>0 for v in blocks.values()),flat=sum(v==0 for v in blocks.values()),
                      down=sum(v<0 for v in blocks.values()),worst=min(blocks.values())))
    return stats
def ceiling(rows,key):
    a=Counter()
    b=Counter()
    st=Counter()
    for r,y in rows:
        k=key(r)
        a[k]+=r.long==y and r.short!=y
        b[k]+=r.short==y and r.long!=y
        st[k]+=1
    base=sum(r.short==y for r,y in rows)
    return dict(cells=len(st),conflicts=sum(bool(a[k]) and bool(b[k])for k in st),
                unrestricted=base+sum(max(0,a[k]-b[k])for k in st),
                preserve=base+sum(a[k]for k in st if b[k]==0),
                opposing_pairs=sum(a[k]*b[k]for k in st),
                irreducible=sum(min(a[k],b[k])for k in st))
def address_info(rows):
    by=defaultdict(list)
    for r,y in rows:by[r.addr].append((r,y))
    items=[]
    ext=tally(rows,True)
    for k,g in sorted(by.items()):
        win=Counter()
        lose=Counter()
        both=neither=diff=0
        for r,y in g:
            a,b=r.short==y,r.long==y
            win[r.group]+=int(b and not a)
            lose[r.group]+=int(a and not b)
            both+=a and b
            neither+=not a and not b
            diff+=r.short!=r.long
        u=sum(win.values());v=sum(lose.values())
        cross=u*v-sum(win[i]*lose[i]for i in win)
        c=ext[k]
        def val(strict):
            opt=pick(c,strict)
            return c[opt,1]-c[opt,-1]
        assert u+v+both+neither==len(g)
        items.append(dict(addr=k,n=len(g),paragraphs=len(win),diff=diff,both=both,neither=neither,
             g=u,l=v,win_paragraphs=sum(x>0 for x in win.values()),loss_paragraphs=sum(x>0 for x in lose.values()),
             cross_pairs=cross,same_pairs=u*v-cross,extension_net=val(False),extension_safe=val(True)))
    return items
def frontier(items,base):
    """Exact loss-budget upper envelope via one choice per address, only two routes."""
    dp={0:0}
    best=max((v['l']for v in items),default=0)
    for item in items:
        g,l=item['g'],item['l']
        if not g:continue
        old=dict(dp)
        for k,v in old.items():dp[k+l]=max(dp.get(k+l,0),v+g)
    result={}
    for budget in (0,1,5,10,25,50,100,200,300,500,1000,sum(i['l']for i in items)):
        net,neg=max((v-k,-k)for k,v in dp.items()if k<=budget)
        result[budget]=dict(correct=base+net,gain=net-neg,loss=-neg)
    return result

def summarize(rows):
    items=address_info(rows)
    c=Counter()
    for v in items:
        c.update({k:v[k]for k in ('n','diff','both','neither','g','l','cross_pairs','same_pairs')})
    base=c['both']+c['l']
    out=dict(totals=c,short=base,long=c['both']+c['g'],per_row=base+c['g'],
             conflicting_codes=sum(bool(v['g']and v['l'])for v in items),
             conflicting_across=sum(v['cross_pairs']>0 for v in items),
             safe_positive_codes=[v['addr'] for v in items if v['g'] and not v['l']],
             gain_codes=[v['addr'] for v in items if v['g']>v['l']],
             address=ceiling(rows,lambda r:r.addr),
             one_action_plus_dictionary=dict(unrestricted=base+sum(i['extension_net']for i in items),
                 preserve=base+sum(i['extension_safe']for i in items)),
             cells=items,frontier=frontier(items,base))
    assert c['n']==len(rows)
    return out

def observation(rows):
    by=defaultdict(Counter)
    visible_rows={}
    hits=Counter()
    by_type=defaultdict(Counter)
    for r,y in rows:
        key=r.prefix
        signature=(r.addr,r.short,r.long,r.loc,r.span)
        if key in visible_rows:assert visible_rows[key]==signature
        visible_rows[key]=signature
        by[key][y]+=1
        hits['all']+=1
        by_type[state(y)]['rows']+=1
        candidates=(
            ('two',y in (r.short,r.long)),
            ('control',y in ('-','?',r.short,r.long)),
            ('parsed',y in ('-','?',r.short,r.long)or y in r.loc),
            ('spans',y in ('-','?',r.short,r.long)or y in r.loc or y in r.span))
        for name,ok in candidates:
            hits[name]+=ok
            by_type[state(y)][name]+=ok
    cap=Counter()
    safe=Counter()
    for key,c in by.items():
        _,s,l,loc,span=visible_rows[key]
        both={s,l}
        control=both|{'-','?'}
        parsed=control|set(loc)
        for name,allowed in (('two',both),('control',control),('parsed',parsed),('spans',parsed|span),('unlimited',set(c))):
            best=max((count for v,count in c.items()if v in allowed),default=0)
            cap[name]+=best
            safe[name]+=c[s]or best
    return dict(unique=len(by),conflicting_inputs=sum(len(v)>1 for v in by.values()),
        rows_in_conflicts=sum(sum(c.values()) for c in by.values()if len(c)>1),
        per_row=hits,by_truth=by_type,visible=cap,visible_safe=safe)
def route(r,policy,extended):
    a=policy.get(r.addr,'S')
    if a=='S':return r.short
    if a=='L':return r.long
    return dict(actions(r,extended)).get(a,r.short)
def cross(rows,extended):
    folds=[[z for z in rows if z[0].fold==i]for i in range(K)]
    tallies=[tally(f,extended)for f in folds]
    out=[]
    totals=defaultdict(Counter)
    for held,part in enumerate(folds):
        fit=merge([m for i,m in enumerate(tallies)if i!=held])
        seen={r.addr for r,y in rows if r.fold!=held}
        report=dict(fold=held,n=len(part),unseen=sum(r.addr not in seen for r,y in part))
        for rule,strict,charge in (('net',False,1),('safe',True,1),('charged',False,2)):
            policy={k:pick(c,strict,charge)for k,c in fit.items()}
            result=compare(part,lambda r:route(r,policy,extended))
            report[rule]=result
        # Optimistic fold-specific ceilings, kept entirely separate from the policies.
        for rule,strict in [('oracle',False),('safe_oracle',True)]:
            table={k:pick(c,strict)for k,c in tallies[held].items()}
            report[rule]=compare(part,lambda r:route(r,table,extended))
            if strict:assert report[rule]['loss']==0
        report['short']=compare(part,lambda r:r.short)
        for k,v in report.items():
            if isinstance(v,dict):
                for name,n in v.items():
                    if name=='worst':totals[k][name]=min(totals[k].get(name,n),n)
                    else:totals[k][name]+=n
        out.append(report)
    return dict(totals=totals,unseen=sum(v['unseen'] for v in out),folds=out)
def leave_one(rows):
    # For each held-out paragraph subtract ALL its contributions, including invisible entities.
    by=defaultdict(list)
    for r,y in rows:by[r.group].append((r,y))
    totals=tally(rows)
    local={g:tally(arr) for g,arr in by.items()}
    def ask(r,strict):
        k=r.addr
        wins=totals[k]['L',1]-local[r.group][k]['L',1]
        wrong=totals[k]['L',-1]-local[r.group][k]['L',-1]
        return r.long if wins>wrong and (not strict or not wrong)else r.short
    return {name:compare(rows,lambda r:ask(r,strict))for name,strict in [('net',False),('safe',True)]}
def audit(rows,retro):
    result=summarize(rows)
    result['observed']=observation(rows)
    assert result['per_row']==result['observed']['per_row']['two']
    result['frozen']=compare(rows,lambda r:r.long if r.allow else r.short)
    if not retro:
        result['local']=compare(rows,lambda r:r.long if r.addr in LOCAL else r.short)
        assert result['frozen']['correct']==result['short']==4410
        assert [result['local'][k]for k in ('correct','gain','loss')]==[4427,283,266]
    result['refinements']={}
    for key,fn in [('code_age',lambda r:(r.addr,r.age)),('code_types',lambda r:(r.addr,r.typ)),
                   ('code_age_types',lambda r:(r.addr,r.age,r.typ)),
                   ('code_values',lambda r:(r.addr,r.short,r.long)),
                   ('code_fold',lambda r:(r.addr,r.fold)),
                   ('code_paragraph',lambda r:(r.addr,r.group)),
                   ('code_trajectory',lambda r:(r.addr,r.entity)),
                   ('visible',lambda r:r.prefix)]:
        result['refinements'][key]=ceiling(rows,fn)
    assert result['refinements']['visible']['unrestricted']==result['observed']['visible']['two']
    result['cv_two']=cross(rows,False)
    result['cv_dictionary']=cross(rows,True)
    result['lopo_two']=leave_one(rows)
    assert result['refinements']['code_fold']['unrestricted']==result['cv_two']['totals']['oracle']['correct']
    assert result['refinements']['code_fold']['preserve']==result['cv_two']['totals']['safe_oracle']['correct']
    return result
def run(root,data):
    post,starts,log=build(root,data)
    assert all(len(x)==9904 for x in post)and all(len(x)==1439 for x in starts)
    result=dict(input=TRAIN,program=digest(Path(__file__).read_bytes()),metadata=log)
    for i,key in enumerate(('causal','retro')):
        result[key]=audit(post[i],bool(i))
        result[key]['initial']=summarize(starts[i])
    return result
if __name__=='__main__':print(json.dumps(run(*[Path(q).resolve()for q in sys.argv[1:]]),
                                         sort_keys=True,separators=(',',':')))
