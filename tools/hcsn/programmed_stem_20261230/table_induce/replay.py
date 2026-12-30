"""Freeze workbook choices before loading WTQ. All three natural panels were previously scored."""
from field import (ROOT,LOCK,json,sha256,sys,need,digest,OPS,Table,Engine,Grid,authored,identity,encode,
                   zero,choose,direct,execute,correct,environments,output_set)
from author import plan
from collections import Counter,defaultdict
import workbook,io,tarfile,re

sys.path.insert(0,str(ROOT.parent/'table_reason'))
import audit as previous
wtq=previous.original
ARMS=('old','zero','first','direct_opt','direct_sparse','clock','no_guard','no_guard_opt','bad','rollback')
TRAIN='training'
HEADER=('generated','correct','gain','loss','both_wrong','same_answer','attempt','fallback')


def decisions(x,cfg,mats,heads):
    out={}
    for k in ARMS:
        if k=='old':j=0
        elif k=='direct_opt':j=direct(x,cfg['direct_plan'])
        elif k=='direct_sparse':j=direct(x,cfg['sparse_plan'])
        elif k=='no_guard_opt':j=direct(x,cfg['ungated_plan'],False)
        else:
            j=choose(heads[k],x,mats[k],protect=k!='no_guard')
        out[k]=execute(x,j),j
    need(out['old'][0]==out['zero'][0])
    need(out['clock']==out['rollback'])
    return out


def forward(cfg,tasks):
    heads={k:Table() for k in ARMS}
    edited=authored(cfg['sparse_plan'])
    bad=edited.copy()
    fault=cfg['rollback']
    if fault:
        bad[fault['seat']]=0
        bad[fault['seat'],fault['op']]=16
        need(identity(bad)==fault['changed'])
    rollback=bad.copy()
    if fault:rollback[fault['seat']]=edited[fault['seat']]
    need(identity(rollback)==cfg['fingerprint'])
    mats=dict(zero=zero(),first=authored(cfg['first_plan']),clock=edited,
              no_guard=edited,bad=bad,rollback=rollback)
    rows=[decisions(x,cfg,mats,heads) for x in tasks]
    signatures={k:digest([r[k][0] for r in rows]) for k in ARMS}
    need(signatures['clock']==signatures['rollback'])
    note=dict(outputs=signatures,hia_calls={k:h.calls for k,h in heads.items() if h.calls},
              attributions=digest([(x.seat,x.deny,[r[k][1] for k in ARMS]) for x,r in zip(tasks,rows,strict=True)]))
    print('committed',digest(note),file=sys.stderr,flush=True)
    return rows,note


def summary(tasks,rows,y):
    def mark(x,r,t,k):
        old=correct(x.old,t)
        output,j=r[k]
        hit=correct(output,t)
        return [int(bool(output)),int(hit),int(hit and not old),int(old and not hit),
                int(not hit and not old),int(output==x.old),int(j!=0),int(j!=0 and x.outputs[j] is None)]
    def blank():return [0]*len(HEADER)
    stats={k:blank() for k in ARMS}
    seats=defaultdict(lambda:[0]*6)
    reasons=Counter()
    differs=0
    guard=[0,0,0]
    for x,r,t in zip(tasks,rows,y,strict=True):
        pre=correct(x.old,t)
        post=correct(r['clock'][0],t)
        free=correct(r['no_guard'][0],t)
        guard[0]+=r['clock'][0]!=r['no_guard'][0]
        guard[1]+=post and not free
        guard[2]+=free and not post
        differs+=r['direct_sparse']!=r['clock']
        reasons[x.deny or 'eligible']+=1
        for k in ARMS:
            for i,v in enumerate(mark(x,r,t,k)):stats[k][i]+=v
        a=seats[x.seat]
        a[0]+=1
        a[1]+=not x.deny
        a[2]+=r['clock'][1]!=0
        a[3]+=x.old!=r['clock'][0]
        a[4]+=post and not pre
        a[5]+=pre and not post
        if x.seat<0 or x.deny:need(r['clock'][0]==x.old)
    new=stats['clock']
    need(new[1]==stats['old'][1]+new[2]-new[3])
    return dict(n=len(tasks),arms=stats,seats=seats,protected=reasons,
                guard_changed_gain_loss=guard,clock_direct_route_differences=differs,
                lossless_progress=new[2]>0 and not new[3])


def synthetic(cfg,validation):
    model=Engine()
    docs=workbook.validation() if validation else workbook.feedback()
    batch=sum(environments(docs,model),[])
    tasks=[x for x,y in batch]
    rows,notes=forward(cfg,tasks)
    s=summary(tasks,rows,[y for x,y in batch])
    if not validation:
        need(s['arms']['old'][1]==cfg['base_hits'] and s['arms']['clock'][1]==cfg['edited_hits'])
    return dict(results=s,outputs=notes,base=model.identity())


def training(ar):
    def fetch(k):
        p=ar.getmember(wtq.ROOT+k)
        need(p.isfile() and 0<p.size<=16000000)
        b=ar.extractfile(p).read()
        need(len(b)==p.size)
        return b
    raw=fetch('data/training.tsv')
    need(len(raw)==1327249)
    lines=raw.decode('utf-8-sig').split('\n')
    header=lines[0].rstrip('\r').split('\t')
    col={n:header.index(n) for n in ['id','utterance','context','targetValue']}
    records=[s.rstrip('\r').split('\t') for s in lines[1:] if s.rstrip('\r')]
    need(len(records)==14152)
    prompts=[]
    for r in records:
        name=wtq.unescape(r[col['context']])
        if name.endswith('.csv'):name=name[:-4]+'.tsv'
        prompts.append((wtq.unescape(r[col['utterance']]),name))
    tables={}
    hashes={}
    for k in sorted(set(k for _,k in prompts)):
        need(re.fullmatch(r'csv/\d+-csv/\d+\.tsv',k))
        b=fetch(k)
        hashes[k]=sha256(b).hexdigest()
        rows=[list(map(wtq.unescape,s.rstrip('\r').split('\t'))) for s in b.decode('utf-8-sig').split('\n')]
        if rows[-1]==['']:rows.pop()
        need(len(rows)>=2 and all(len(z)==len(rows[0]) for z in rows))
        tables[k]=(None,rows[0],rows[1:])
    return prompts,tables,dict(split=TRAIN,question_digest=sha256(raw).hexdigest(),
                      table_digest=digest(hashes),tables=len(tables)),(None,None,records,col)


def replay(cfg,ar,panel):
    if panel==TRAIN:prompts,tables,info,meta=training(ar)
    else:prompts,tables,info,meta=previous.data(ar,panel=='confirm')
    model=Engine()
    groups=defaultdict(list)
    for i,(q,k) in enumerate(prompts):groups[k].append((i,q))
    tasks=[None]*len(prompts)
    for k,group in groups.items():
        why,h,rows=tables[k]
        need(why is None)
        grid=Grid(h,rows)
        for i,q in group:tasks[i]=encode(model,grid,q)
    predicted,notes=forward(cfg,tasks)
    _,_,records,fields=meta
    y=[output_set(list(map(wtq.unescape,z[fields['targetValue']].split('|')))) for z in records]
    stats=summary(tasks,predicted,y)
    if panel==TRAIN:
        old=json.loads((ROOT.parent/'table_joint'/'RESULTS.json').read_bytes())
        need(info['question_digest']==old['source']['question_digest'])
        need(info['table_digest']==old['source']['table_digest'])
        reference=old['results']['all']['arms']['clock']
    else:
        old=json.loads((ROOT.parent/'table_reason'/(panel.upper()+'.json')).read_bytes())
        need(old['proposals']['answers']['clock']==notes['outputs']['old'])
        reference=old['results']['all']['arms']['clock']
    need(reference[:2]==stats['arms']['old'][:2])
    return dict(source=info,results=stats,outputs=notes,base=model.identity())


def run():
    b=(ROOT/'PLAN.json').read_bytes()
    need(b==(json.dumps(plan(),sort_keys=True,indent=1)+'\n').encode())
    cfg=json.loads(b)
    in_sample=synthetic(cfg,False)
    holdout=synthetic(cfg,True)
    raw=wtq.SOURCE.read_bytes()
    need(sha256(raw).hexdigest()==wtq.PIN)
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as ar:
        reports={k:replay(cfg,ar,k) for k in ('diagnostic','confirm',TRAIN)}
    return dict(schema='hepta.table_induce.replay.v1',lock=sha256(LOCK).hexdigest(),
          plan=sha256(b).hexdigest(),authority='DENY_ALL',external_actions=0,sql_execution=False,
          arms=HEADER,seats=['n','eligible','attempt','changed','gain','loss'],
          feedback=in_sample,synthetic=holdout,wtq_source=wtq.PIN,all_natural_reanalysis=reports)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
