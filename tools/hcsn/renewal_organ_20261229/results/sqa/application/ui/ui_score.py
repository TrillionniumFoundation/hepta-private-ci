"""Post-application semantic audit, TRAIN references only."""
from pathlib import Path
import sys,json,hashlib
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ui_cases import need,draw,load,INPUT,A,B
KEY='ff4c5d32025e337c4d5e4b34b4594082a73eed8a7038f807a8c14acdd0844c28'
def summarize(p,q,g,k,receipt):
    done=json.loads(Path(receipt).read_bytes())
    need(not done['label_access']and done['stored_real_images']==0,'application')
    need([done[x]for x in ['input_sha256','g6_sha256','typed_sha256']]==[INPUT,A,B],'inputs')
    rows=draw(p,q,g)
    obs=done['metrics']
    z=obs['all']
    need(z['tasks']==z['pixel_rollback']==z['occlusion_refused']==len(rows)
        and z['files']==3*len(rows),'observation')
    ref=load(k,KEY)
    groups=defaultdict(Counter)
    for side,kind,j,t,tab,prompt,(old,new),_ in rows:
        target=set(map(tuple,ref[j][t]))
        x=target==set(old);y=target==set(new)
        for label in ['all',kind,side+'/'+kind]:
            groups[label].update(tasks=1,first=int(t==0),g6=x,typed=y,repairs=y and not x,
             losses=x and not y,both_wrong=not x and not y,both_exact=x and y,
             g6_empty=not old,typed_empty=not new,
             g6_empty_cell_text=sum(not tab[i+1][j]for i,j in old),
             typed_empty_cell_text=sum(not tab[i+1][j]for i,j in new),
             mutations=len(old)+len(set(old)^set(new)),undo_events=len(set(old)^set(new)))
    for key,d in groups.items():
        need(all(obs[key][name]==d[name]for name in ['tasks','mutations','undo_events']),'events')
        need(d['typed']-d['g6']==d['repairs']-d['losses'],'differences')
    return dict(scope='TRAIN only; draw and deliberately selected stress cases are separate',
              group_denominators='one target turn per distinct table',outcomes={k:dict(v)for k,v in groups.items()})
if __name__=='__main__':print(json.dumps(summarize(*sys.argv[1:]),sort_keys=True,separators=(',',':')))
