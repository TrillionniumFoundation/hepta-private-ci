"""Re-score named neighbours, counting matches to old and to new files separately."""
from collections import Counter
from registry import *
from screen_test import refs


def verify_scores():
    audit=load(HOME/'results/audit.json')
    before,small,tiny=refs()
    original={k:v.keys for k,v in before.items()}
    target=[{name:bytes(masked(r)) for name,r in load(HOME/'data'/(repo+'.json')).items()
             if r and len(r)>=8} for repo in ARMS]
    for i,repo in enumerate(ARMS):
        local=original.copy()
        hits=Counter()
        for name,q in target[i].items():
            row=audit[repo][name]
            for group,panel in [('prior',local),('opposite',target[1-i]),('first_short',small),('older_short',tiny)]:
                record=row[group]
                if not panel:
                    check(record['score']==-1.,'no peer')
                    continue
                nearest=record['closest']
                check(similarity(q,bytes(panel[nearest]))==record['score'],'recorded match')
                if group.endswith('_short'):
                    check((record['score'],nearest)==max((similarity(q,bytes(v)),k) for k,v in panel.items()),'short')
            if row['status']=='near':
                # Attribute by one nearest match. Keep ties explicitly.
                labels=[]
                if row['prior']['score']==row['score']:
                    labels.append('old' if row['prior']['closest'] in original else 'earlier_new')
                if row['first_short']['score']==row['score']:
                    labels.append('old_short')
                if row['opposite']['score']==row['score']:
                    labels.append('opposite')
                hits['+'.join(labels)]+=1
            local[repo+'/'+name]=q
        print(repo,len(target[i]),'comparable, near by nearest',dict(hits),flush=True)


if __name__=='__main__':
    verify()
    verify_scores()
