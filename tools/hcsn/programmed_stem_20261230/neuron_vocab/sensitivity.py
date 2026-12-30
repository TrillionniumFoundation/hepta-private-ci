"""Post hoc leave-one-address-out audit. Row selection uses path exposure, never the reference label."""
from bridge import *
import ledger,front,proof,tempfile
import compile_route as rust

class WithoutOne:
    def __init__(self,prior,full,key):
        self.prior,self.full,self.key=prior,full,key
    def get(self,key,default):
        return (self.prior if key==self.key else self.full).get(key,default)

def evidence(t,q):
    state,y,trail=reference(t,q)
    keys=tuple((a,q[i+2]) for i,a in enumerate(trail if state else trail[:-1]))
    return (state,y,trail),keys
def native(tmp,t,age,ordered,formal):
    exe,meta=rust.emit(tmp,t,age)
    data,r=rust.run(tmp,exe,ordered,formal)
    check=proof.verify(t,ordered,formal,(data,r,meta))
    result=r['formal'][0]
    check['role_sha256']=sig(result['formal'])
    check['votes_sha256']=sig(result['votes_error'])
    check['binding']=result['tuple']
    print('verified fixed bank',age,check['numeric'],flush=True)
    return data,result['formal'],check

def run(corpus,deps,tmp):
    locked()
    sealed=read(HERE/'RESULTS.json')
    need(sealed['locks']['program']==sig(freeze()))
    lex,p,u=cut(corpus)
    full={**p,**u}
    stream,flags,idx,main,stats=front.plan(corpus,deps,tmp,lex)
    need(sig(stream)==sealed['locks']['modes'] and sig(stats)==sealed['locks']['front'])
    codes=stream['field']
    raw=read(corpus/'questions.json')
    touched=defaultdict(list)
    before=[]
    for i,q in enumerate(codes):
        res,keys=evidence(full,q)
        before.append(res)
        for hop,k in enumerate(keys):
            if k in u:touched[k].append((i,hop))
    need(set(touched)<=set(u))
    # Prefer an address visited as a later hop on as many real inputs as possible.
    pivot=min(touched,key=lambda k:(-sum(h>0 for i,h in touched[k]),k))
    ranked=sorted((i for i,h in touched[pivot] if h),key=lambda i:sha(b'NVP1-later\0'+raw[i].encode()))
    need(ranked)
    chosen=ranked[:24]
    physical=[codes[i] for i in chosen]+[NULL]*(24-len(chosen))
    # Use the exact population of all 9,000 prompts, plus the null code for padding.
    ordered=sorted(set(codes)|{NULL})
    absent=full.copy()
    if pivot in p:absent[pivot]=p[pivot]
    else:del absent[pivot]
    j=ledger.Journal(absent)
    ticket=j.write({pivot:u[pivot]})
    need(j.model==full)
    a,va,ca=native(tmp,j.model,3,ordered,physical)
    j.undo(ticket)
    j.deny(ticket)
    need(j.model==absent)
    b,vb,cb=native(tmp,j.model,7,ordered,physical)
    j.write({pivot:u[pivot]})
    c,vc,cc=native(tmp,j.model,8,ordered,physical)
    need(j.model==full and va==vc and a==c and ca['bank']==cc['bank']==sealed['mechanism'][2]['bank'])
    need(ca['votes_sha256']==cc['votes_sha256'] and len({v['binding'] for v in [ca,cb,cc]})==3)
    need(len({v['packet'] for v in [ca,cb,cc]})==1)
    now=dict(zip(ordered,b,strict=True))
    held={i for i,h in touched[pivot]}
    need(all(now[q][:2]==list(before[i][:2]) for i,q in enumerate(codes) if i not in held))
    loo=[]
    changes=Counter()
    affected=set()
    changed_rows=set()
    for k,records in sorted(touched.items()):
        view=WithoutOne(p,full,k)
        for i,h in records:
            s,y,path=before[i]
            s1,y1,path1=reference(view,codes[i])
            if k==pivot:need(now[codes[i]][:2]==[s1,y1])
            loo.append((i,h,s,y,s1,y1,k))
            changes['route_changes']+=path!=path1
            changes['status_changes']+=s!=s1
            changes['later_hop_exposure']+=h>0
            if y!=y1:
                affected.add(i)
                changed_rows.add(k)
                changes['different_answers']+=1
                changes['later_hop_different_answers']+=h>0
                changes['changed' if y and y1 else 'lost' if y else 'gained']+=1
    # Check only after all predictions have been fixed.
    sys.path[:0]=[str(HERE),str(FP)]
    from score import labels
    groups,gold,names=labels(corpus,lex)
    def vote(i,y):
        return 'silent' if not y else 'right' if names[y] in gold[i][1] else 'wrong'
    def delta(items):
        return dict(Counter(vote(i,y)+'->'+vote(i,y1) for i,y,y1 in items))
    formal=[(i,x[1],z[1]) for i,x,z in zip(chosen,va,vb)]
    result={'program':sha(Path(__file__).read_bytes()),'primary':sig(sealed),'requests':len(u),
            'observed_rows':len(touched),'unobserved_rows':len(u)-len(touched),
            'row_question_pairs':len(loo),'pair_totals':dict(changes),
            'distinct_questions_with_answer_change':len(affected),
            'distinct_rows_with_answer_change':len(changed_rows),
            'all_pairs':delta((i,y,y1) for i,h,s,y,s1,y1,k in loo),
            'pairs_digest':sig(loo),'pivot':list(pivot),'pivot_exposures':len(held),
            'pivot_later_hops':len(ranked),'pivot_removed_action':'revert' if pivot in p else 'delete',
            'pivot_all_touched':delta((i,before[i][1],now[codes[i]][1]) for i in held),
            'pivot_formal_count':len(chosen),'pivot_formal':delta(formal),
            'control':dict(untouched=len(codes)-len(held),other_output_changed=0,
                           distinct_formal_strings=len({raw[i] for i in chosen})),
            'native':[ca,cb,cc],'authority':'DENY_ALL','external_actions':0}
    path=HERE/'SENSITIVITY.json'
    if path.exists():need(read(path)==result)
    else:put(path,result)
    print('sensitivity',sha(path.read_bytes()),flush=True)
if __name__=='__main__':
    need(len(sys.argv) in (3,4))
    args=[Path(s).resolve() for s in sys.argv[1:]]
    with tempfile.TemporaryDirectory(dir=HERE) as td:
        folder=Path(td)
        rust.prepare(folder,args[2] if len(args)==3 else None)
        run(args[0],args[1],folder)
