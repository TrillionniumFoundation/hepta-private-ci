"""Timestamp and UTC date overlap. Does not require the new settlements."""
import sys
from replay import np, SAMPLE, PIN, HISTORY, read, DAY, OUT, save_csv, sha


def examine(path):
    assert sha(SAMPLE)==PIN
    rows = []
    with np.load(SAMPLE,allow_pickle=False) as src, np.load(path,allow_pickle=False) as feature:
        previous = {}
        for k in 'T'+HISTORY:
            p = read(src,k,src)
            previous[k] = p.t,p.t[p.ix]
        original = np.concatenate([t for t,_ in previous.values()])
        observed = np.concatenate([t for _,t in previous.values()])
        previous['original_union'] = original, observed
        for k in 'BCF':
            t = feature[k+'_t']
            ix = feature[k+'_ix']
            for old,(a,b) in previous.items():
                rows.append(dict(panel=k,other=old,utc_day_overlap=len(np.intersect1d(t//DAY,a//DAY)),
                    slot_overlap=len(np.intersect1d(t,a)),obs_overlap=len(np.intersect1d(t[ix],b)),
                    closest_ms=int(np.min(np.abs(t[:,None]-a[None,:])))))
            previous[k] = t,t[ix]
    save_csv(OUT/'overlap.csv',rows)


if __name__=='__main__':
    examine(sys.argv[1])
