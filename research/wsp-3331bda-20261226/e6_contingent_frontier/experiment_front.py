"""Freeze public candidate generation and choices. Read independent law only after seal."""
from front import F,np,sys,OUT,record,read,tag,clock,Counter,encoded,CLEAN,MODEL
from choose import plan_public
from panels import versions,challenge,oldcases,target
from evaluate import sealed,assessor

def main(mode,group):
    assert group in ('old','new') and mode in ('dev','freeze','run','verify')
    if mode=='freeze':
        print(record('lock.json',versions(),mode))
        return
    env=record('lock.json',versions(),'dev' if mode=='dev' else 'verify')
    if mode=='dev':
        assert group=='old'
    panel=oldcases() if group=='old' else challenge()
    if mode=='dev':
        panel=panel[:3]
    cost_start=clock()
    assert encoded(MODEL)==CLEAN
    anchor=clock()-cost_start
    rows=[]
    receipt=[]
    for name,p in panel:
        t=clock()
        old,batch,goal,paid=target(name,p)
        entry=plan_public(p,old,batch,goal,paid)
        item=sealed(entry)
        entry['costs']['whole']=clock()-t
        rows.append((name,p,entry))
        receipt.append([name,item])
        print('selected',name,item['status'],item.get('ablation',{}).get('extra_active'),flush=True)
    t=clock()
    assert encoded(MODEL)==CLEAN
    anchor+=clock()-t
    lock=record('choices_'+group+'.json',dict(env=env,ids=tag(panel),decisions=receipt),mode)
    print('sealed',lock,flush=True)
    result,details=assessor(rows)
    file='time_'+group+'.json'
    book=dict(anchor=anchor,ns={name:entry['costs'] for name,p,entry in rows})
    if mode=='verify':
        book=read(file)
    assert list(sorted(book['ns']))==sorted(details)
    result['timing']=record(file,book,mode)
    total=Counter()
    for name,costs in book['ns'].items():
        total.update(costs)
    result['seconds']={k:v/1.e9 for k,v in total.items()}
    result['seconds']['anchor']=book['anchor']/1.e9
    result['lock']=lock
    result['frontier']=[]
    for i in range(0,len(details),5):
        keys=sorted(details)[i:i+5]
        result['frontier'].append(record('menu_%s_%d.json'%(group,i//5),{k:details[k] for k in keys},mode))
    print(record('scores_'+group+'.json',result,mode))
if __name__=='__main__':
    main(sys.argv[1],sys.argv[2])
