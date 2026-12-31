"""Synthetic cases with no source data."""
import itertools,math,numpy as np,json
from r2q_vote import matrix,serialize,CLASSES,Vote
from r2q_judge import signs
from r2q_policy import infer
from rq_slots import columns
from sheet_split import check,write,sha
def probe(head,child,parent,built,out,h):
    from pathlib import Path
    patch=json.loads((Path(__file__).resolve().parent/'r2q_child.json').read_bytes())
    bad=serialize()
    bad['f32'][0][0]+=1
    try:Vote(bad)
    except ValueError:pass
    else:raise RuntimeError('bad matrix accepted')
    count=0
    for model,w in ((parent,matrix()),(child,matrix(patch['off']))):
        for n in (0,1,2):
            for letters in itertools.combinations(range(len(CLASSES)),n):
                y=w[list(letters)].astype('i4').sum(axis=0)
                sort=np.sort(y)
                got=model.winner([CLASSES[k]for k in letters])
                check(got==(int(y.argmax()),int(sort[-1]-sort[-2])),'aggregate')
                count+=1
    tested=0
    for a in range(41):
        for b in range(41):
            p=signs(dict(enumerate([1]*a+[-1]*b+[0]*5)))
            v=sum(math.comb(a+b,j)for j in range(a,a+b+1))
            check(p['p']==v/2**(a+b)and p['tie']==5,'test')
            tested+=1
    t=dict(header=['City','Score','Zone'],types=['text','real','text'],
           rows=[['Elm',7,'East'],['Birch',4,'West'],['Pine',8,'West']])
    cases=[('What is the city where zone is East?',[0,0,[[2,0,'East']]],True),
           ('What is the highest score in zone West?',[1,1,[[2,0,'West']]],True),
           ('How many cities have score below 8?',[0,3,[[1,2,8]]],False),
           ('What is the total number of cities in zone East?',[0,3,[[2,0,'East']]],False),
           ('Which city has score greater than 4?',[0,0,[[1,1,4]]],False)]
    checks=[]
    for q,goal,adm in cases:
        ans,_,_=infer(columns(t),q,head,child,parent)
        check(ans['edited']==goal and bool(ans['gate'])==adm,'synthetic grammar')
        checks.append((ans['old']==goal,ans['edited']==goal,bool(ans['strict']),adm))
    t['rows'][0][2]='Z'
    short=infer(columns(t),'Which city is in zone Z?',head,child,parent)[0]
    check(short['edited']==[0,0,[[2,0,'Z']]],'short literal')
    t['rows'].reverse()
    check(short==infer(columns(t),'Which city is in zone Z?',head,child,parent)[0],'row order')
    result=dict(protocol=h,artifact=built,vote=child.vm.details(),packet=head.hia.details(),bank=head.bank.details(),
         votes=count,exact_signs=tested,grammar=checks,one_letter=True,reordered=True,corrupt_rejected=True)
    print(write(out/'r2q_probe.json',result))
