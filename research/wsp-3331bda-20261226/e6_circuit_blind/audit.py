"""Check sealed source hashes and aggregate all cases without selecting successes."""
from study import *
from pathlib import Path


def read(f):
    record=json.loads((HERE/f).read_bytes())
    for name,pin in record.get('files',{}).items():assert digest(name)==pin
    return record


def main():
    d=read('results.json')
    assert read('seal.json')==manifest() and digest('seal.json')==d['seal']
    assert len(NAMES)==7 and sorted(d['models'])==sorted(NAMES)
    assert d['holdout']==len(held())==336
    assert d['controls']==read('development.json')['controls']
    for field in ['source','state','rank','real','discrepancy']:
        assert d['models']['e6'][field]==read('development.json')['models']['e6'][field]
    subset=read('compressed.json')['results']
    assert subset['e6']['collision']['rejected']
    precision=read('precision.json')
    assert set(precision['at_least_one_collision'])==set(range(21))
    assert precision['all_unique']==[21,22,23,24]
    R=read('silent.json')['results']
    rows={};repair=[]
    for k,m in d['models'].items():
        assert m['source']==R[k]['source']==load(k)[1]
        assert m['state']['axis_order']and m['state']['bus_order']
        assert m['real']['rows']==85704 and m['real']['proved_24']
        assert m['rank']['actions']['single']==0
        assert m['rank']['quantized']['36']['single']==85704
        assert m['rank']['named']['single']==3571
        assert len(m['rejected_double'])==2
        for name,val in m['problems'].items():
            assert val['exact_effective'] and val['compact'] and val['original_retained']
            assert val['declared']['score_changes']==val['declared']['command_changes']==0
            rows.setdefault(name,[]).append(val)
        assert subset[k]['n']==subset[k]['located']==subset[k]['restored_effective']==13
        assert len(m['cache'][1])==3
        for v in m['cache'][0]:assert v['found'] and v['restored']
        for entry in R[k]['controls']:
            assert not entry['visible_on_three']
            if entry['type']=='flip':
                assert not entry['compatible'] and entry['after'] is None
            else:
                assert entry['compatible'] and entry['one_square_twin']
                assert entry['after']['max_score']==0
                repair.append(entry)
    def pooled(which,keys):
        return {a:{s:sum(x[a][s] for k in keys for x in rows[k])
                       for s in ('command_changes','score_changes')}for a in which}
    measures=['before','blind','declared']
    physical=[sum(m['cache'][0][i]['before']['command_changes']for m in d['models'].values())
         for i in range(4)]
    return dict(total=7*2*85704,confirmation=6*2*85704,actual_cases=7*13,
       held_per_case=len(held()),isolated_bridge=pooled(measures,
          ['charges','delay','active','reset','alias11','bank','mixed']),
       output=pooled(measures,['polarity','wait_read','read_repair','repair_belief']),
       mixed=pooled(measures,['combined']),intact=pooled(measures,['intact']),
       cache_command_changes=physical,slow_bias=dict(tests=len(repair),
          max_signed_error=max(abs(v['inferred_signed']-v['type'])for v in repair),
          max_square_error=max(abs(v['inferred_two_squares']-v['type'])for v in repair),
          before=sum(v['before']['command_changes']for v in repair)),
       files={f:digest(f)for f in ('seal.json','results.json','development.json',
                 'precision.json','compressed.json','silent.json','test_decode.py','audit.py')})


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=2))
