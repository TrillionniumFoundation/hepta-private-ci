"""Reconcile native and independent integer runs with the original held-out controls."""
from predict import *
import numpy as np


def verify(which):
    data=json.loads((HERE/(which+'.json')).read_bytes())
    raw=json.loads((HERE.parent/'causal_lexical_20261229'/(which+'.json')).read_bytes())
    n=21*(128 if which=='authors' else 48)
    check(data['group']==raw['group']==which and data['hcsn_reference']==raw['reference'],'reference')
    check(data['native_checks']==raw['all_targets']==n*960 and data['cases']==15*n and
          data['restores']==raw['restores']==2*n and 49<=data['maximum_denominator_bits']<=109,'count')
    check(data['threshold']==raw['limit']==2e-7 and data['failures']==data['actions']==0,'threshold')
    worst=data['max_absolute_nll_error']
    check(len(data['worst_by_book'])==21 and worst==max(data['worst_by_book'])<2e-7,'observed error')
    check(np.max(abs(np.array(data['worst_by_book'])-raw['rational_worst_by_book']))<1e-13 and
          np.max(abs(np.array(data['means'])-raw['rational_means']))<1e-13,'independent integer reference')
    return dict(targets=data['native_checks'],means_checked=data['cases'],max_nll_error=worst,
                initial_failures=sum(d['count'] for d in raw['q48_failures']),final_failures=0)


if __name__=='__main__':
    print(json.dumps({name:verify(name) for name in ('slots','authors')},indent=2))
