"""Recalculate all paired trials, teacher updates and hashes without reading any books."""
from trial import checked
from editor import HERE,Teacher,check,digest,summary,np
import json
import hashlib


def main():
    books=checked()
    folder=HERE/'results'
    report=json.loads((folder/'report.json').read_bytes())
    check(report['books']==[r['id'] for r in books],'author alignment')
    runs=[]
    for name in report['books']:
        b=(folder/(name+'.json')).read_bytes()
        check(hashlib.sha256(b).hexdigest()==report['results'][name],'trial digest')
        trial=json.loads(b)
        check([s['episode'] for s in trial]==[1,2,3,4],'episodes')
        runs.append(trial)
        for model in ('M0','M1'):
            teacher=Teacher(None)
            for idx,s in enumerate(trial):
                counts=np.array(s['groups'])
                check(np.sum(counts)==2048 and counts.shape==(3,),'query size')
                r=s['models'][model]
                check(digest(np.stack([teacher.b,teacher.a]))==r['before'],'teacher memory')
                check(np.max(abs(teacher.mix()-r['inherited']))<1e-12,'mixture')
                loss=np.array(r['group_losses'])
                check(np.max(abs(counts@loss/counts.sum()-r['strengths']))<1e-11,'group totals')
                for k,v in r['receipts'].items():
                    check(abs(v['direct']-r['metrics'][k])<=v['largest_gap']+1e-12 and
                          max(v['protected'],v['edited'])<.0001,'readout error')
                if idx==0:
                    check(len({v['matrix'] for v in r['receipts'].values()})==1,'initial identity')
                if idx<3: teacher.update(loss,counts)
    stats=summary(runs)
    check(stats==report['stats'],'recapitulation')
    check(stats['edits']==32*len(books),'edits')
    print(json.dumps(dict(trajectories=len(runs),edits=stats['edits'],primary=stats['M1']['comparisons']['A0'])))


if __name__=='__main__': main()
