"""Check the recorded repeated and interleaved CPU input layouts and isolated timing summaries."""
from statistics import median
import json,struct,math
from verify import verify,root,sha
def main():
    blobs,receipt=verify()
    script='shape_result.json'
    data=json.loads(blobs[script])
    keys=sorted(data['retained']['pair'])
    assert keys==['0-0','0-1','1-0','1-1']
    methods=['native','singles','series']
    cases=[]
    for i,k in enumerate(keys):
        anchors=[(j,data['retained']['pair'][j]['A']) for j in keys]
        A=dict(anchors)[k]
        assert len(A)==36
        for width in (1,2,3,4,8,16,32,64):
            for kind in ('copy','mix'):
                count=width if kind=='copy' else sum(anchors[(i+j)%4][1]==A for j in range(width))
                record=data['repeated'][k][str(width)][kind]
                for mode in methods:
                    out=record[mode]
                    assert out['rows']==width
                    assert len(out['first'])==4 and all(math.isfinite(struct.unpack('>d',bytes.fromhex(h))[0]) for h in out['first'])
                    assert 1<=out['exact_anchor_copies']<=count
                    reference=data['repeated'][k]['1']['copy'][mode]['first']
                    cases.append(dict(width=width,kind=kind,method=mode,key=k,expected_copies=count,observed_equal=out['exact_anchor_copies'],
                                      first_matches_own_singleton=reference==out['first']))
    summary={}
    for m in methods:
        part=[v for v in cases if v['method']==m]
        summary[m]=dict(rows=len(part),within_batch_equal=sum(v['observed_equal'] for v in part),
                        within_batch_available=sum(v['expected_copies'] for v in part),
                        first_anchor_mismatches=sum(not v['first_matches_own_singleton'] for v in part))
    times={}
    for width in ['1','2','8','32','64']:
        group=data['timing'][width]
        times[width]={}
        for m in methods:
            series=group[m]['ns']
            assert len(series)==9 and min(series)>0
            assert median(series)==group[m]['median']
            times[width][m]=median(series)
    report=dict(source=sha((root/'layout.py').read_bytes()),receipt=receipt,aggregate=summary,
                widths_by_median_ns=times,cases_with_any_difference=[v for v in cases if not v['first_matches_own_singleton'] or
                        v['expected_copies']!=v['observed_equal']],scope='Diagnostic only, repeated references share anchor rows.')
    print(summary,times)
    dst=root/'LAYOUT.json'
    if dst.exists():assert json.loads(dst.read_bytes())==report
    else:
        with dst.open('x') as f:json.dump(report,f,indent=2)
if __name__=='__main__':main()
