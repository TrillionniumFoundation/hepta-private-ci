"""Release the scheduled prefixes and serialize each transient choice before final grading."""
from propose import *
from bounds import bound,choose as select
from fractions import Fraction
from collections import Counter

def panel(folder,split):
    lock=json.loads((HERE/(split.upper()+'_LOCK.json')).read_bytes())
    programs0,meta=programs()
    demand(lock['candidates']==meta['generations']+[digest(APIN)])
    b=(Path(folder)/('ff-'+split+'.bin')).read_bytes()
    demand(sha256(b).hexdigest()==lock['decisions'])
    a=np.frombuffer(b,dtype='i1').reshape(65,lock['n'])
    demand(a.min()>=-1 and a.max()<=6)
    z=a//3
    u=np.flatnonzero((z[1:]!=z[0]).any(0)).tolist()
    demand(sorted(lock['order'])==u)
    return lock,z

def record(a,b,feedback):
    gain=loss=claims=sample=0
    for i,y in feedback.items():
        if a[i]==b[i]:
            continue
        sample+=1
        gain+=int(y==b[i])
        loss+=int(y==a[i])
        claims+=int(y==-1 and a[i]==-1 and b[i]>=0)
    r=bound(int((a!=b).sum()),sample,gain,loss)
    return dict(**r,new_false=claims)

def partial(folder):
    split='train'
    lock,z=panel(folder,split)
    order=lock['order']
    # The public file has mixed columns. The selector receives only labels at requested indices.
    source_rows=source(folder,split)
    table={}
    batches=[]
    native=Native()
    for j in range(1,4):
        prefix=(len(order)*j+3)//4
        for i in order[len(table):prefix]:
            table[i]=OBJECT.get(source_rows[i][1],-1)
        demand(len(table)==prefix)
        rs=[record(z[0],y,table) for y in z[1:]]
        options=select(rs,native)
        winner=options['minimum']
        chosen=lock['candidates'][winner]
        if winner<64:
            back=load()
            view=compile_program(back,fields(),winner,native)
            demand(digest(view)==chosen and digest(back)==lock['candidates'][0])
        else:
            for f,p in APIN.items():
                demand(sha256((HERE.parent/'action_field'/f).read_bytes()).hexdigest()==p)
        batches.append(dict(reviewed=prefix,options=options,staged=chosen,
            qualifying={key:sum(not item['new_false'] and item[key]>0 and item['observed_gain']>0 for item in rs)
                        for key in options},choice_records={str(i):rs[i-1] for i in sorted(set(options.values())) if i},
            all_records_digest=digest(rs),evidence_digest=digest(list(table.items()))))
    return dict(first=lock['candidates'][0],n=lock['n'],disagreements=len(order),stages=batches,hia=native.calls,
            cumulative_reviews=len(table),authority='DENY_ALL',executed=False,production_updated=False)

if __name__=='__main__':
    print(json.dumps(partial(sys.argv[1]),sort_keys=True,indent=1))
