"""Archive verification only. Does not read the original corpora or rerun HIA."""
from vocabulary import *


def verify(source):
    r=json.loads((THIS/(source+'.json')).read_bytes())
    n=128 if source=='authors' else 48
    rep=json.loads((THIS.parent/'causal_lag2_20261229'/source/'report.json').read_bytes())
    check(rep['loss']==r['reference'] and rep['sizes']==list(SIZES) and rep['third']==(source=='authors')
          and r['group']==source and len(r['worst_by_book'])==len(r['rational_worst_by_book'])==21,'cohort')
    check(r['external_actions']==0 and r['all_targets']==n*21*320*3 and r['restores']==n*21*2
          and r['cumulative_words_verified']==256*r['native_calls'] and 0<r['peak_snapshot']<=16+55*383,'checks')
    limit=r['limit']
    check(limit==2e-7 and max(r['worst_by_book'])==r['maximum_mean_error']
          and r['q48_passed']==(r['maximum_mean_error']<limit)
          and max(r['rational_worst_by_book'])<limit,'criterion')
    check([i for i,f in enumerate(r['worst_by_book']) if f>=limit]==
          [f['book_index'] for f in r['q48_failures']],'exceptions')
    check(r['q48_passed']==(source=='slots') and len(r['q48_failures'])==(0 if source=='slots' else 1),'observed outcome')
    for i,label in enumerate(SIZES):
        for j,lag in enumerate(('0','32','128','256','all')):
            arms=rep['arms'][label][lag]
            for k,method in enumerate(('edited','frozen')):
                check(abs(r['edited_frozen_mean'][i][j][k]-arms[method]['mean'])<=r['maximum_mean_error']+1e-12,'Q48 means')
            check(abs(r['rational_means'][i][j]-arms['edited']['mean'])<limit,'unrounded posterior')
    return dict(full_targets=r['all_targets'],q48_passed=r['q48_passed'],native_calls=r['native_calls'],
                out_of_tolerance=sum(f['count'] for f in r['q48_failures']),rational_passed=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--tables',type=Path)
    a=p.parse_args()
    if a.tables:
        for size in SIZES:load_table(a.tables,size)
    old=json.loads((THIS/'original_slots.json').read_bytes())
    new=json.loads((THIS/'slots.json').read_bytes())
    check(all(v==new[k] for k,v in old.items()),'first numeric run')
    print(json.dumps({name:verify(name) for name in ('slots','authors')},indent=2))
