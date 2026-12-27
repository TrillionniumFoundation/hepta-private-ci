"""Coverage and best fixed three-piece subset of the previously built bank."""
from base import *
from frontier import frontier

def source():
    tasks,_=data()
    bank=read('frontier.json')
    masks=list(map(int,bank['full']['masks']))
    order=list(bank['order'])
    for name in ['four','rebuilt']:
        X=vectors(name)
        groups,z=coverage(tasks,X)
        for i,m in enumerate(z):
            masks[i]|=m<<len(order)
        order.extend(name+'_'+str(k) for k in range(4))
    table=frontier(masks,len(order))[:3]
    print([e['best'] for e in table],[order[k] for k in table[-1]['example']],flush=True)
    return dict(order=order,masks=[str(m) for m in masks],table=table)
if __name__=='__main__':
    d=source()
    write3('catalog3.json',d,sys.argv[1])
