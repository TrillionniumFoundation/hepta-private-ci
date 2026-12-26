"""Necessary conditions determined solely from sealed actions and their dates."""
import sys, json
from replay import OUT, np, ACTIONS, DAY, sha, save_csv

def main(path):
    rows = []
    with np.load(path, allow_pickle=False) as data:
        for k in 'BCF':
            source = OUT / ('fresh_' + k + '_actions.json')
            doc = json.loads(source.read_text())
            assert doc['seal'] == sha(OUT / 'sealed.json')
            dates = data[k + '_t'] // DAY
            assert len(dates) == doc['slots']
            for record in doc['paths']:
                decisions = ACTIONS[record['code']].ravel()
                days = len(np.unique(dates[decisions != 0]))
                both = bool(np.any(decisions == 1) and np.any(decisions == -1))
                rows.append(dict(panel=k, regime=record['regime'], family=record['family'],
                     dates=len(np.unique(dates)), active_dates=days,
                     calls=int(np.sum(decisions == 1)), puts=int(np.sum(decisions == -1)),
                     absolute_possible=int(days >= 3), strict_possible=int(days >= 3 and both),
                     sealed_actions=sha(source)))
    save_csv(OUT / 'fresh_support.csv', rows)
    print('fresh_support.csv', sha(OUT / 'fresh_support.csv'), flush=True)

if __name__ == '__main__':
    main(sys.argv[1])
