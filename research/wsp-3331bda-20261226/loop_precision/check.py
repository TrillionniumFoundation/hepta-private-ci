"""Check archived receipts without reading the data or model."""
from pathlib import Path
from hashlib import sha256
import json

HERE=Path(__file__).resolve().parent


def digest(name):
    return sha256((HERE/name).read_bytes()).hexdigest()


def main():
    study,cert,cross=(json.loads((HERE/name).read_bytes()) for name in
                      ('results.json','certificate.json','intervention.json'))
    assert study['seal']==sha256(b''.join((HERE/k).read_bytes()
                          for k in ('PROTOCOL.md','execution.py','study.py'))).hexdigest()
    assert all(digest(k)==pin for k,pin in study['source_sha256'].items())
    assert cert['executor']==cross['executor']==digest('execution.py')
    assert cert['source']==digest('certificate.py') and cross['source']==digest('intervention.py')
    assert study['development']['indices']==list(range(4))
    assert study['confirmation']['indices']==list(range(24,36))
    for mode,v in study['modes'].items():
        totals=v['counts']
        assert sum(totals[k] for k in ('unique','tied','wrong','invalid'))==3600
        for k,n in totals.items():
            assert n==sum(row['counts'][k] for row in v['heads'])
    for arm in ('b_gauge','h_gauge'):
        m=study['modes'][arm]
        assert m['counts']['onehot']==3600
        assert m['counts']['pos_inf']==m['counts']['neg_inf']==0
        assert cert['modes'][arm]['geometry']['key_query_pairs']==3240000
    for stage in ('development','confirmation'):
        trials=study[stage]['runs']
        for k,r in trials.items():
            total=r['counts']
            assert len(r['loops'])==total['n']==len(study[stage]['indices'])
            assert total['exact']==r['flags'].count('1')
            assert total['valid']>=total['shortest']>=total['tie']
        assert trials['b_shift']['counts']['valid']==0
        for k in ('b_gauge','b_square_center','h_gauge','h_shift'):
            assert trials[k]['output']==trials['b_gauge']['output']
            assert trials[k]['counts']['exact']==trials[k]['counts']['n']
    assert cross['summary']['wrong']['exact']==cross['summary']['reverse']['exact']==0
    assert cross['summary']['tie']['exact']==cross['summary']['all']['exact']==4
    shared=json.loads((HERE/'common.json').read_bytes())
    assert shared['protocol']==digest('COMMON.md')
    assert all(digest(k)==v for k,v in shared['sources'].items())
    assert shared['indices']==list(range(36,40))
    for m in shared['modes'].values():
        assert m['exact']==len(m['loops'])==4
        assert m['report']['counts']['unique']==3600
        assert m['report']['raw_abs']<65504
        assert m['proof']['preactivation_error']<m['proof']['half_gap']
    print('Verified four shared-scale executions and',len(study['modes']),'attention configurations,',
          sum(r['counts']['n'] for s in ('development','confirmation')
              for r in study[s]['runs'].values()),'attempts and both local certificates.')


if __name__=='__main__':
    main()
