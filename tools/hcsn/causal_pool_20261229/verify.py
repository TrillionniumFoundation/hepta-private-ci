"""Check the prediction receipts. No original documents required."""
from pool import ROOT,check,checked_reserve,digest,np,json,hashlib,summary


def review():
    names=[r['id'] for r in checked_reserve()]
    result={}
    for size,d in (('0.1B',1024),('0.5B',2048),('1B',2560)):
        folder=ROOT/'results' if size=='0.1B' else ROOT/'results'/size
        with (folder/'policy.npy').open('rb') as src:
            policy=np.load(src,allow_pickle=False)
        r=json.loads((folder/'report.json').read_bytes())
        check(digest(policy)==r['teacher'] and policy.shape==(7,d+1) and
              policy.dtype==np.float32 and np.isfinite(policy).all(),'readout')
        data=json.loads((folder/'authors.json').read_bytes())
        check(set(data)==set(names),'all authors')
        for key,episodes in data.items():
            check([a['episode'] for a in episodes]==[1,2,3,4],'timing')
            for j,a in enumerate(episodes):
                scores=a['scores']
                check(scores['peer']['policy']==r['teacher'],'identity')
                if j:
                    check(episodes[j-1]['update']['after']==scores['local']['policy'],'local handoff')
                else:
                    check(scores['reset']==scores['local'] and scores['peer']==scores['combined'],'cold')
                p=scores['peer']['nll']
                q=scores['local']['nll']
                expected=(np.log(2)-np.logaddexp(-2048*p,-2048*q))/2048
                check(abs(expected-scores['sequential']['nll'])<1e-10,'marginal')
                check(max(scores['sequential']['max_excess'])<=np.log(2)+1e-8,'regret')
                check(all(0<row['nll']<100 and row.get('error',0)<.0001 for row in scores.values()),'domain')
        stats=summary({k:data[k] for k in names})
        check(stats==r['report'],'summary')
        result[size]=dict(shared=stats['peer']['passed'],combined=stats['combined']['passed'],means=stats['means'])
    z=json.loads((ROOT/'results/integer.json').read_bytes())
    check(z['implementation']==hashlib.sha256((ROOT.parent/'causal_mixcheck_20261229/mixcheck.py').read_bytes()).hexdigest(),'integer code')
    check([v['id'] for v in z['records']]==names and all(r['exact_terminal'] for r in z['records'])
          and z['peak']<=z['total_bound']+1e-8,'Q48 replay records')
    return result


if __name__=='__main__':
    print(json.dumps(review(),indent=2))
