"""Analysis-only comparisons, after the first generator experiment."""
from process_locations_eval import *
from process_location_patch import FAMILIES,patch,undo
PATCH='a9f094625c25953abcc99ed85ff820d5d501207603c144077ca23fe476298600'
def trial(train):
    data=train.read_bytes()
    check(sha(data)==LOCK and sha(Path(__file__).with_name('process_locations.py').read_bytes())==WEIGHT
          and sha(Path(__file__).with_name('process_location_patch.py').read_bytes())==PATCH,'identity')
    table=list(map(json.loads,data.splitlines()))
    reference=[r['states']for r in table]
    order=[(i,visible(r))for i,r in enumerate(table)]
    results=defaultdict(list)
    edits=defaultdict(Counter)
    groups=defaultdict(Counter)
    checks=Counter()
    for i,row in order:
        field=LocationField(row)
        labels=[list(map(canon,q))for q in reference[i]]
        text=list(map(canon,field.ss))
        anchors={'local':legacy.predict(row,'local'),'instant':field.predict('instant'),'window':old_window.predict(row,'bounded',1),'state':field.predict()}
        for a,base in anchors.items():
            results[a].append(base)
            for family in FAMILIES if a=='local'else ('eligible',):
                name=a+'_'+family
                y,delta=patch(field,base,family)
                check(undo(y,delta)==base and patch(field,y,family)==(y,()),'reversible correction')
                checks['undo_and_idempotent']+=1
                check(all(old=='?'and val not in ('-','?','')and k for prev,cur in zip(base,y)for k,(old,val)in enumerate(zip(prev,cur))if old!=val),'scope')
                for e in delta:
                    v=labels[e.slot][e.tick]
                    c=edits[name]
                    c['n']+=1;c['gain']+=e.after==v;c['loss']+=e.before==v
                    c['both_wrong']+=v not in (e.before,e.after)
                    c['from_prior']+=e.source<e.tick
                    c['delayed_gain']+=e.source<e.tick and e.after==v
                    c['delayed_loss']+=e.source<e.tick and e.before==v
                    c['previously_absent']+=labels[e.slot][e.tick-1]=='-'
                results[name].append(y)
        for j,x in enumerate(labels):
            for t,v in enumerate(x[1:],1):
                if v in ('-','?'):continue
                for k in group(v,j,t,labels,text):
                    q=groups[k];q['n']+=1
                    for name,pred in results.items():q[name]+=pred[i][j][t]==v
    metrics={};hits={}
    for k,m in results.items():
        hit,value=eval_arm(order,m,reference)
        value['outputs']=sha(b''.join(jsonb(x)for x in m))
        metrics[k]=value;hits[k]=hit
    comparisons={}
    for name,k in edits.items():
        base=name.split('_')[0]
        tab=paired(hits[name],hits[base])
        comparisons[name+'/'+base]=tab
        check(tab['post']['gain']==k['gain'] and tab['post']['loss']==k['loss'],'grouped gains')
        check(tab['post_exists']['gain']==tab['post_exists']['loss']==tab['named_location']['loss']==0,'retention')
    return dict(only_training=True,post_hoc=True,source=LOCK,weights=WEIGHT,patch=PATCH,controls=checks,
            changes=edits,arms=metrics,paired=comparisons,groups=groups)
if __name__=='__main__':
    os.umask(0o077)
    print(write(Path(sys.argv[2]),jsonb(trial(Path(sys.argv[1])))))