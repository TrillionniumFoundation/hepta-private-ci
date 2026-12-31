"""Independent SQA coordinate-set scorer. Stdlib only. No raw records in output."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json, math, re, sys
from pathlib import Path

SOURCE='791a07ef90d6e736c186b25009d3c10cb38624b879bb668033445a3ab8892f64'
SIZES={'train':12276,'dev':2265,'test':3012}
TRAIN_SHA=('79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2','ff4c5d32025e337c4d5e4b34b4594082a73eed8a7038f807a8c14acdd0844c28')
def need(ok,code):
    if not ok:raise ValueError(code)
def sha(b):return sha256(b).hexdigest()
def encoded(x):return (json.dumps(x,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
def invalid(x):raise ValueError('nonfinite')
def pairs(xs):
    o={}
    for k,v in xs:
        need(k not in o,'duplicate JSON key');o[k]=v
    return o
def jload(x):
    try:return json.loads(x,parse_constant=invalid,object_pairs_hook=pairs)
    except (TypeError,ValueError,UnicodeError,RecursionError):raise ValueError('malformed JSON') from None
def lines(b):
    need(type(b)is bytes and b and b.endswith(b'\n') and b'\r' not in b,'expected LF JSONL')
    return [jload(x) for x in b[:-1].split(b'\n')]
def rate(n,d):return n/d if d else None

@dataclass(frozen=True,slots=True)
class Episode:
    table:bytes
    nrows:int
    ncols:int
    prompts:tuple
    reference:tuple
    @property
    def dialog(self):return self.table,self.prompts
    def prefix(self,t):return self.table,self.prompts[:t+1]
    def local(self,t):return self.table,self.prompts[t]
def coords(seq,n,r,c):
    need(type(seq)is list and len(seq)==n,'turn count')
    out=[];duplicates=0
    for cells in seq:
        need(type(cells)is list,'coordinate list')
        v=set()
        for cell in cells:
            need(type(cell)is list and len(cell)==2,'coordinate dimension')
            x,y=cell
            need(type(x)is int and type(y)is int and 0<=x<r and 0<=y<c,'coordinate domain')
            v.add((x,y))
        out.append(frozenset(v))
        duplicates+=len(cells)-len(v)
    return tuple(out),duplicates
def parse(data,key):
    questions=lines(data);targets=lines(key)
    need(questions and len(questions)==len(targets),'source length mismatch')
    rows=[]
    for q,g in zip(questions,targets):
        need(type(q)is list and len(q)==2,'source shape')
        table,prompts=q
        need(type(table)is list and len(table)>1 and type(table[0])is list and len(table[0])>0,'missing table')
        c=len(table[0]);r=len(table)-1
        need(all(type(w)is list and len(w)==c and all(type(t)is str for t in w)for w in table),'nonrectangle')
        need(type(prompts)is list and prompts and all(type(t)is str for t in prompts),'no questions')
        answer,dup=coords(g,len(prompts),r,c)
        need(dup==0,'key projection should be deduplicated')
        rows.append(Episode(sha256(encoded(table)).digest(),r,c,tuple(prompts),answer))
    return rows
def read_data(path,split,input_sha256=None,key_sha256=None):
    p=Path(path)
    meta=jload((p/'audit.json').read_bytes())
    a=(p/'input.jsonl').read_bytes()
    need(split in SIZES and meta['archive']==SOURCE and meta['split']==split,'partition identity')
    need(input_sha256 is None or sha(a)==input_sha256,'sealed input')
    need(key_sha256 is None or meta['key']==key_sha256,'sealed key')
    b=(p/'key.jsonl').read_bytes()
    need(sha(a)==meta['input'] and sha(b)==meta['key'],'source bytes')
    if split=='train':need((sha(a),sha(b))==TRAIN_SHA,'unrecognized training input')
    rows=parse(a,b)
    hist=Counter(str(t)for ep in rows for t in range(len(ep.prompts)))
    need(sum(hist.values())==meta['turns']==SIZES[split] and hist==meta['positions'],'position denominator')
    need(len(rows)==meta['sessions'] and len({ep.table for ep in rows})==meta['unique_tables'],'table denominator')
    need(max(ep.nrows for ep in rows)==meta['max_rows'] and max(ep.ncols for ep in rows)==meta['max_cols'],'bounds')
    return rows
def read_arm(rows,b,expected=None):
    if expected is not None:need(sha(b)==expected,'prediction bytes')
    seq=lines(b);need(len(seq)==len(rows),'dialogue length mismatch')
    out=[];duplicates=0
    for d,g in zip(rows,seq):
        v,k=coords(g,len(d.prompts),d.nrows,d.ncols)
        duplicates+=k;out.append(v)
    return out,duplicates
def sign(w,l,draw):
    need(all(type(k)is int and k>=0 for k in [w,l,draw]),'sign counts')
    n=w+l
    mass=sum(math.comb(n,j)for j in range(min(w,l)+1))
    p=min(Fraction(1),Fraction(2*mass,1<<n))
    return dict(wins=w,losses=l,ties=draw,non_ties=n,p=float(p),exact=str(p),below_005=p<Fraction(1,20))
def table_test(table_deltas):
    z=Counter((d>0)-(d<0)for d in table_deltas)
    return sign(z[1],z[-1],z[0])
def index(rows):
    out={k:Counter()for k in ['table','dialog','prefix','local','question']}
    for d in rows:
        out['table'][d.table]+=1
        out['dialog'][d.dialog]+=1
        for i,q in enumerate(d.prompts):
            out['prefix'][d.prefix(i)]+=1;out['local'][d.local(i)]+=1;out['question'][q]+=1
    return out
def overlaps(a,b):
    result={}
    for k in a:
        shared=a[k].keys()&b[k].keys()
        result[k]=dict(distinct=len(shared),left=sum(a[k][x]for x in shared),right=sum(b[k][x]for x in shared))
    return result
def duplicate_stats(rows,idx):
    out={}
    for k,h in idx.items():
        out[k]=dict(n=sum(h.values()),unique=len(h),extra=sum(h.values())-len(h),
          repeated_groups=sum(v>1 for v in h.values()),in_repeated=sum(v for v in h.values() if v>1))
    for k,events in (
        ('dialog',((d.dialog,d.reference) for d in rows)),
        ('prefix',((d.prefix(t),a) for d in rows for t,a in enumerate(d.reference))),
        ('local',((d.local(t),a) for d in rows for t,a in enumerate(d.reference)))):
        y=defaultdict(Counter)
        for key,answer in events:y[key][answer]+=1
        out[k].update(conflicting_groups=sum(len(c)>1 for c in y.values()),
                      in_conflict=sum(sum(c.values())for c in y.values() if len(c)>1),
                      independent_majority_upper=sum(max(c.values())for c in y.values()))
    return out
def causal_exact_upper(rows):
    # One branch per visible next question. Choose a common current output for all
    # dialogues at this prefix; only matching dialogues can remain fully correct.
    def descend(g,t):
        children=defaultdict(lambda:defaultdict(list))
        for d in g:
            if t<len(d.prompts):children[d.prompts[t]][d.reference[t]].append(d)
        done=sum(len(d.prompts)==t for d in g)
        return done+sum(max(descend(q,t+1)for q in byanswer.values())for byanswer in children.values())
    groups=defaultdict(list)
    for d in rows:groups[d.table].append(d)
    return sum(descend(g,0) for g in groups.values())
def same_inputs(rows,pred):
    tests={k:{} for k in ['prefix','local','previous_cells','previous_rows']}
    bad=Counter();first=Counter()
    for d,y in zip(rows,pred):
        prev=None
        for i,ans in enumerate(y):
            loc=d.local(i)
            keys={'prefix':d.prefix(i),'local':loc,'previous_cells':(loc,prev),
                  'previous_rows':(loc,None if prev is None else frozenset(a for a,_ in prev))}
            for k,v in keys.items():
                if v in tests[k]:
                    first[k]+=1
                    bad[k]+=ans!=tests[k][v]
                else:tests[k][v]=ans
            prev=ans
    return {k:dict(compared=first[k],different=bad[k])for k in tests}
def bit_rows(rows,pred):
    need(len(rows)==len(pred),'unaligned dialogue count')
    out=[]
    for d,a in zip(rows,pred):
        need(len(a)==len(d.reference),'unaligned turn count')
        out.append(tuple(int(y==z)for y,z in zip(a,d.reference)))
    return out
def balanced_duplicates(rows,bits,idx):
    # Evaluate each distinct input with unit weight without choosing a favorable label.
    weights=Counter();totals=Counter();first_hits=Counter();seen=set()
    for d,v in zip(rows,bits):
        def visit(tag,identity,n,hit):
            key=(tag,identity)
            weights[tag]+=hit/n
            if key not in seen:
                first_hits[tag]+=hit
                seen.add(key);totals[tag]+=1
        visit('dialog',d.dialog,idx['dialog'][d.dialog],int(all(v)))
        for i,h in enumerate(v):
            for k,u in [('prefix',d.prefix(i)),('local',d.local(i)),('question',d.prompts[i])]:
                visit(k,u,idx[k][u],h)
    return {k:dict(groups=n,first_instance_correct=first_hits[k],mean_within_group=weights[k]/n)
            for k,n in sorted(totals.items())}

def outcome(rows,pred,bits,train_idx,idx):
    all_tables=defaultdict(lambda:[0,0,0,0])
    pos=defaultdict(lambda:[0,0])
    slices=defaultdict(lambda:[0,0])
    exact=steps=hit=first=partial=miss=empty=empty_gold=none=recovered=ended_right=lost_recovered=first_bad=0
    transitions=Counter();after_miss=[0,0]
    def add(k,val):
        slices[k][0]+=1;slices[k][1]+=int(val)
    for d,predicted,flags in zip(rows,pred,bits):
        total=len(flags);good=sum(flags);complete=int(total==good)
        exact+=complete;steps+=total;hit+=good;first+=flags[0];none+=good==0
        first_bad+=not flags[0]
        recovered+=any(x==0 and y==1 for x,y in zip(flags,flags[1:]))
        ended_right+=good<total and flags[-1]
        lost_recovered+=any(flags[i-1] and not flags[i] and any(flags[i+1:])for i in range(1,total))
        tab=all_tables[d.table]
        tab[0]+=1;tab[1]+=complete;tab[2]+=total;tab[3]+=good
        for k,u in [('table',d.table),('dialog',d.dialog)]:
            add(k+('_seen_train' if u in train_idx[k]else '_new_train')+'_dialogs',complete)
            add(k+('_repeated' if idx[k][u]>1 else '_once')+'_dialogs',complete)
        for t,(y,z,v)in enumerate(zip(predicted,d.reference,flags)):
            pos[t][0]+=1;pos[t][1]+=v
            if t:transitions[str(flags[t-1])+str(v)]+=1
            if 0 in flags[:t]:after_miss[0]+=1;after_miss[1]+=v
            if not y:empty+=1
            if not z:empty_gold+=1
            if not v:
                if y&z:partial+=1
                else:miss+=1
            for k,u in [('table',d.table),('dialog',d.dialog),('prefix',d.prefix(t)),('local',d.local(t)),('question',d.prompts[t])]:
                add(k+('_seen_train' if u in train_idx[k]else '_new_train')+'_turns',v)
                add(k+('_repeated' if idx[k][u]>1 else '_once')+'_turns',v)
    need(steps==hit+partial+miss,'turn partition')
    n=len(rows);nt=len(all_tables)
    conditional={}
    for b in ['0','1']:
        k=transitions[b+'1'];q=transitions[b+'0']+k
        conditional[b]=dict(correct=k,total=q,rate=rate(k,q))
    return dict(dialogues=n,dialog_exact=exact,dialog_rate=rate(exact,n),dialog_all_wrong=none,
       turns=steps,turn_exact=hit,turn_rate=rate(hit,steps),partial=partial,disjoint_wrong=miss,
       empty=empty,empty_gold=empty_gold,first=first,first_rate=rate(first,n),later=hit-first,later_total=steps-n,
       later_rate=rate(hit-first,steps-n),transitions={b:transitions[b]for b in ['00','01','10','11']},given_previous=conditional,
       recovered_after_any_error=recovered,ends_correct_after_error=ended_right,lost_then_recovered=lost_recovered,
       turns_after_any_error=after_miss,position=dict(pos),slices=dict(slices),table_count=nt,
       macro_dialog=math.fsum(a[1]/a[0]for a in all_tables.values())/nt,
       macro_turn=math.fsum(a[3]/a[2]for a in all_tables.values())/nt,
       same_input_checks=same_inputs(rows,pred),distinct_input_scores=balanced_duplicates(rows,bits,idx))

def compare(rows,left,right,L,R,train_idx,idx):
    totals=defaultdict(lambda:[0,0,0,0])
    bytable=defaultdict(lambda:[0,0,0,0])
    pairs=Counter()
    def add(k,x,y):
        # left success * 2 + right success, bins both wrong, loss, gain, both right.
        totals[k][2*x+y]+=1
    for d,a,b,v,w in zip(rows,left,right,L,R):
        sa,sb=int(all(v)),int(all(w))
        add('dialogs',sa,sb)
        table=bytable[d.table];table[0]+=1;table[1]+=sa-sb
        table[2]+=len(v);table[3]+=sum(v)-sum(w)
        for k,u in [('table',d.table),('dialog',d.dialog)]:
            add(k+('_seen_train' if u in train_idx[k]else '_new_train')+'_dialogs',sa,sb)
            add(k+('_repeated' if idx[k][u]>1 else '_once')+'_dialogs',sa,sb)
        changed=any(x!=y for x,y in zip(a,b))
        pairs['changed_dialogues']+=changed
        pairs['changed_turns']+=sum(x!=y for x,y in zip(a,b))
        pairs['mixed_repair_and_loss']+=any(x>y for x,y in zip(v,w)) and any(x<y for x,y in zip(v,w))
        pairs['repair_with_no_dialog_gain']+=(sa<=sb and any(x>y for x,y in zip(v,w)))
        pairs['loss_with_no_dialog_loss']+=(sa>=sb and any(x<y for x,y in zip(v,w)))
        pairs['dialogues_with_turn_loss']+=any(x<y for x,y in zip(v,w))
        for t,(x,y)in enumerate(zip(v,w)):
            add('turns',x,y);add('first' if t==0 else 'later',x,y)
            for k,u in [('table',d.table),('dialog',d.dialog),('prefix',d.prefix(t)),('local',d.local(t)),('question',d.prompts[t])]:
                add(k+('_seen_train' if u in train_idx[k]else '_new_train')+'_turns',x,y)
                add(k+('_repeated' if idx[k][u]>1 else '_once')+'_turns',x,y)
    slices={k:dict(n=sum(v),both_wrong=v[0],loss=v[1],gain=v[2],both_exact=v[3],net=v[2]-v[1])for k,v in sorted(totals.items())}
    def sub(turn=False):
        d=bytable.values();q=2 if turn else 0
        return table_test(x[q+1]for x in d),math.fsum(x[q+1]/x[q]for x in d)/len(d)
    test,mean=sub()
    tt,mt=sub(True)
    return dict(slices=slices,output=dict(pairs),no_turn_loss=slices['turns']['loss']==0,
       no_dialog_loss=slices['dialogs']['loss']==0,same_answers=pairs['changed_turns']==0,
       dialog_table_sign=test,turn_table_sign=tt,mean_table_dialog_delta=mean,mean_table_turn_delta=mt)
def plan_pairs(plan,names):
    out=[]
    def add(a,b):
        need(a in names and b in names,'missing arm')
        if (a,b) not in out:out.append((a,b))
    for arm in names:need(type(arm)is str and re.fullmatch(r'[A-Za-z][A-Za-z0-9_.-]{0,79}',arm),'arm name')
    for p in plan.get('pairs',[]):
        p=p.split('/') if isinstance(p,str)else p
        need(type(p)in (list,tuple) and len(p)==2,'pair')
        add(*p)
    for k in ('initial','static','previous','linear'):
        if plan.get(k):add(plan['final'],plan[k])
    generations=plan.get('generations',[])
    for a,b in zip(generations[1:],generations):add(a,b)
    return out
def history(bits,order):
    if not order:return {}
    def counters(which):
        def values(b):return [x for seq in b for x in seq]if which=='turns'else [int(all(seq))for seq in b]
        path=[values(bits[n])for n in order]
        born=set();ever_lost=set();recovered=set();trace=[]
        for current in path:
            right={i for i,x in enumerate(current)if x}
            lost=born-right
            ever_lost.update(lost)
            recovered.update(ever_lost&right)
            born.update(right)
            trace.append(dict(correct=len(right),ever_correct=len(born),absent_after_old_hit=len(lost)))
        return dict(ever_lost=len(ever_lost),regained_after_loss=len(recovered),still_lost=len(lost),no_loss_ever=not ever_lost,trace=trace)
    return dict(order=order,turns=counters('turns'),dialogs=counters('dialogs'))
def panel(rows,arms,plan,train_idx,dups=None):
    need(rows and arms,'empty panel')
    names=list(arms);pp=plan_pairs(plan,names)
    idx=index(rows)
    scores={};bits={}
    for k in names:
        bits[k]=bit_rows(rows,arms[k])
        scores[k]=outcome(rows,arms[k],bits[k],train_idx,idx)
        scores[k]['duplicate_coordinates_ignored']=(dups or {}).get(k,0)
    return dict(denominators={'tables':len(idx['table']),'dialogs':len(rows),'turns':sum(len(d.reference)for d in rows)},
      duplicates=duplicate_stats(rows,idx),causal_dialog_oracle_upper=causal_exact_upper(rows),
      overlap_train=overlaps(idx,train_idx),arms=scores,
      pairs={a+'/'+b:compare(rows,arms[a],arms[b],bits[a],bits[b],train_idx,idx) for a,b in pp},
      history=history(bits,plan.get('generations',[])))
def metrics(r,plan):
    f=plan['final']
    out={}
    for role in ('initial','static','previous','linear'):
        if not plan.get(role):continue
        z=r['pairs'][f+'/'+plan[role]]
        def positive(k):
            v=z['slices'].get(k)
            return None if v is None or not v['n']else v['net']>0
        out[role]=dict(strict_dialog=positive('dialogs'),strict_turn=positive('turns'),
                       strict_later=positive('later'),no_dialog_loss=z['no_dialog_loss'],no_turn_loss=z['no_turn_loss'],
                       novel_table_dialog=positive('table_new_train_dialogs'),novel_table_turn=positive('table_new_train_turns'),
                       exact_same=z['same_answers'])
    return out
def score(train,panels,plan):
    """train is a data folder. panels is a list of {split,data,arms,sha256?}."""
    need(type(panels)is list and panels,'panels')
    selected=[s['split']for s in panels]
    need(selected==['train']or sorted(selected)==['dev','test'],'train control or sealed dev/test pair required')
    for spec in panels:
        need(spec['arms']and set(spec['arms'])==set(panels[0]['arms']),'mismatched arms')
        plan_pairs(plan,list(spec['arms']))
        if spec['split']!='train':
            need(re.fullmatch('[0-9a-f]{64}',spec.get('input_sha256','')),'missing input seal')
            expected=spec.get('sha256')
            need(expected and set(spec['arms'])==set(expected),'unsealed outputs')
            for k,f in spec['arms'].items():
                need(sha(Path(f).read_bytes())==expected[k],'unsealed prediction bytes')
    # Check all raw prediction bytes and all input commitments before holdout keys.
    for spec in panels:
        if spec.get('input_sha256') is not None:
            need(sha((Path(spec['data'])/'input.jsonl').read_bytes())==spec['input_sha256'],'sealed input')
    training=read_data(train,'train')
    tidx=index(training)
    output={'panels':{},'prediction_sha256':{},'posthoc':True}
    splits={};preds={};dups={}
    for x in panels:
        name=x['split']
        need(name in SIZES and name not in splits,'split')
        rows=read_data(x['data'],name,x.get('input_sha256'),x.get('key_sha256'))
        a={};d={};h={}
        if x.get('sha256') is not None:need(set(x['sha256'])==set(x['arms']) and all(type(v)is str and re.fullmatch(r'[0-9a-f]{64}',v) for v in x['sha256'].values()),'hash coverage')
        for k,path in x['arms'].items():
            b=Path(path).read_bytes()
            a[k],d[k]=read_arm(rows,b,(x.get('sha256')or{}).get(k));h[k]=sha(b)
        splits[name]=rows;preds[name]=a;dups[name]=d
        output['prediction_sha256'][name]=h
        output['panels'][name]=panel(rows,a,plan,tidx,d)
    names=list(splits)
    need(names and all(set(m)==set(preds[names[0]])for m in preds.values()),'mismatched arms')
    if len(names)>1:
        combined=[r for n in names for r in splits[n]]
        pa={k:[v for n in names for v in preds[n][k]]for k in preds[names[0]]}
        pd={k:sum(dups[n][k]for n in names)for k in pa}
        output['cross']={a+'/'+b:overlaps(index(splits[a]),index(splits[b])) for i,a in enumerate(names) for b in names[i+1:]}
        output['panels']['combined']=panel(combined,pa,plan,tidx,pd)
    output['gates']={k:metrics(v,plan)for k,v in output['panels'].items()}
    output['primary']=None
    if set(names)=={'dev','test'}:
        need(all(x.get('sha256')for x in panels),'sealed pair required for formal scoring')
        primary=plan['final']+'/'+plan['initial']
        sign_result=output['panels']['combined']['pairs'][primary]['dialog_table_sign']
        pos=all(output['gates'][k]['initial'][m]for k in ['dev','test']for m in ['strict_dialog','strict_turn'])
        output['primary']=dict(grouped_sign=sign_result,each_panel_improved=pos,passed=bool(sign_result['below_005']and pos))
    return output
if __name__=='__main__':
    cfg=jload(Path(sys.argv[1]).read_bytes())
    print(json.dumps(score(cfg['train'],cfg['panels'],cfg['plan']),sort_keys=True,separators=(',',':'),allow_nan=False))
