"""Compile a finite semantic exercise book. No benchmark access."""
from roles import HERE,N,ROLES,Reader,identity,np,need,json
from itertools import product

EXERCISES=[
    ('Show the name of the shop with the highest price',0),
    ('What is the greatest number of votes for shop Ash?',1),
    ('What was the lowest number of votes for Ash?',2),
    ('What is the average number of votes?',5),
    ('How many votes did shop Ash receive?',0),
    ('What is the number of votes for Ash?',0),
    ('What is the total number of votes for Ash and Bee?',4),
    ('Count the number of price entries',3),
    ('What is the price for Ash and Bee added up?',4),
    ('Show the total revenue of Ash',0),
    ('How many names are there?',3),
    ('Give the peak price',1),
    ('Give the bottommost price',2),
    ('Give the typical price',5)
]
COLUMNS=['name','price','votes','total revenue']
TYPES=['text','real','real','real']


def probe(m,word):
    samples=[]
    for r,(template,label) in enumerate(EXERCISES):
        item=m.code(template.replace('Ash',word),COLUMNS,TYPES)
        need(item[2]==r)
        samples.append((item,label))
    return samples


def grade(m,batch,w,mode):
    return [int(m.run(x,w,mode)[0]==y) for x,y in batch]


def write():
    m=Reader()
    core=probe(m,'Ash')
    w=np.zeros((N,6),np.int8)
    variants=[w.copy()]
    log=[]
    while True:
        was=grade(m,core,w,'hia48')
        changed=False
        for i,((j,a,r,k),label) in enumerate(core):
            if was[i] or w[r].any(): continue
            # Minimize L1, favor inhibition-free ties, larger excitation last.
            choices=sorted(product((4,8,12,16),(0,4,8,12,16)),key=lambda z:(z[0]+5*z[1],z[1],z[0]))
            for add,drop in choices:
                z=w.copy()
                z[r,:]=-drop
                z[r,label]=add
                if m.run(core[i][0],z)[0]!=label: continue
                now=grade(m,core,z,'hia48')
                need(min(x-y for x,y in zip(now,was))>=0 and sum(now)>sum(was))
                log.append(dict(role=ROLES[r],row=r,old=identity(w),new=identity(z),
                                coefficients=z[r].tolist(),before=sum(was),after=sum(now)))
                w=z
                variants.append(w)
                changed=True
                break
            if changed:break
        if not changed: break
    origin=variants[0]
    for b,c in zip(variants,variants[1:]):
        need((b!=c).any(1).sum()==1)
    restored=w.copy()
    for step in reversed(log):
        need(identity(restored)==step['new'])
        restored[step['row']]=0
        need(identity(restored)==step['old'])
    need(np.array_equal(restored,origin))
    test=probe(m,'Pine Hill')
    return dict(roles=ROLES,shape=list(w.shape),probe_labels=len(core),source='handwritten',
                initial=grade(m,core,origin,'hia48'),final=grade(m,core,w,'hia48'),
                entity_swap=grade(m,test,w,'hia48'),manual_target=[y for _,y in core],
                edits=log,weights=w.tolist(),restored=identity(restored),calls=m.base.calls,
                authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(write(),indent=1,sort_keys=True))
