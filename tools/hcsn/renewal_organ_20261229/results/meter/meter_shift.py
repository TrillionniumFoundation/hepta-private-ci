"""Identical prefix and exposed context. Last class alone reverses the utility."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from meter_margin import q,e,challenge,compute,Margin,answerer,need
def main():
    q.install()
    edges=compute()
    head,rows=challenge()
    tail=q.ID[::-1]
    obs=[]
    result=[]
    for last in [tail,q.ID]:
        m=Margin('icons',head,edges)
        log=[]
        for target,errors in rows[:34]+[(tail,(0,0)),(last,(0,0))]:
            p=m.parent
            b=m.b
            r=m.r
            a=m.begin()
            child,n=q.drive('icons',p,a,answerer('icons',target,errors[a]))
            need(child==target,'identified')
            log.append([a,b,r,p,m.rows[r][2]])
            m.finish(child,n)
        # Reference measured separately after selected trajectory is complete.
        old=q.drive('icons',p,b,answerer('icons',last,0))
        obs.append(e.digest(log))
        result.append([a,b,r,n,old[1],old[1]-n])
    need(obs[0]==obs[1] and result[0][-1]>0>result[1][-1],'non-identifiability')
    return dict(parent=tail,edge=edges[tail],before=obs[0],columns=['arm','base','streak','queries','baseline','gain'],
                local=result[0],broken=result[1])
if __name__=='__main__':print(e.code(main()).decode())
