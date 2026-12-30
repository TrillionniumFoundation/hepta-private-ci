from pathlib import Path
import sys,json,math
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from world_data import group_rows,TYPES,check,key
from world_metric import visit,nextboard,rollout
from world_parser import read,predict
from height_parser import predict as repaired
from collections import Counter
def same_scene(b,tol):
    return all(abs(point[1]-.1)<=tol for point in b)
def run(root):
 g=read(HERE/'role_direct.json')
 report={}
 for group in TYPES:
    stats=Counter()
    for s in group_rows(root,group,'train'):
        check(s['complete'],'train sequence')
        a=b=s['initial'];base=[];fix=[];first=False
        for t in s['steps']:
            for row in t['rows']:
                stats['single']+=1
                if row['decoration']!='digit':
                    stats['height_change_single']+=int(same_scene(row['board'],.0001)!=same_scene(row['board'],1/256+.0001))
            row=t['rows'][0]
            r=dict(row,board=a);v=dict(row,board=b)
            ref=predict(r,g);cur=repaired(v,g);base.append(ref);fix.append(cur)
            q=visit(r,t['gold'],ref);z=visit(v,t['gold'],cur)
            stats.update(steps=1,changes=int(ref!=cur),old=q['joint'],new=z['joint'],
                 won=int(z['joint']>q['joint']),lost=int(z['joint']<q['joint']),
                 collisions_old=q['collision'],collisions_new=z['collision'])
            if not first and ref!=cur:
                check(a==b and not same_scene(a,.0001) and same_scene(b,1/256+.0001),'departure')
                first=True
            a=nextboard(a,ref);b=nextboard(b,cur)
        f,h=rollout(s,base),rollout(s,fix)
        stats.update(worlds=1,diverged=int(first),old_all=f['all_steps'],new_all=h['all_steps'],
            old_objects=f['object_hits'],new_objects=h['object_hits'],old_final=f['final_all'],new_final=h['final_all'])
    report[group]=dict(stats)
 return report
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1))
