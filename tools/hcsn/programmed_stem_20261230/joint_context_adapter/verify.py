"""Offline integrity and arithmetic checks. Does not need the corpus or the compiler."""
from pathlib import Path
from hashlib import sha256
import json,math,sys
D=Path(__file__).resolve().parent
def sha(name):return sha256((D/name).read_bytes()).hexdigest()
def load(name):return json.loads((D/name).read_bytes())
def check_file(file):
    files=set()
    for line in (D/file).read_text().splitlines():
        h,name=line.split()
        assert name==Path(name).name and name not in files and not (D/name).is_symlink()
        assert sha(name)==h
        files.add(name)
    return files
def close(x,y):
    assert math.isclose(x,y,rel_tol=1.e-12,abs_tol=1.e-11),(x,y)
import struct
CUTS=[2048,4096,6144,8192]
NAMES=['share10','fusion']
def validate_metric(m,n):
    assert m['n']==n and 0<m['nll'] and 0<=m['hits']<=n
    close(m['mean_nll'],m['nll']/n)
    close(m['bits_per_byte'],m['mean_nll']/math.log(2))
def controls(t):
    assert t['driver_seconds']>0
    obs=t['cost']
    assert [a['seen']for a in obs]==[0,*CUTS]
    for a,b in zip(obs,obs[1:]):
        for field in ['forecast_ns','observe_ns','elapsed_ns','profile_ns']:
            assert a[field]<=b[field]
        assert a['init_ns']==b['init_ns']
    for row in obs:
        n=row['seen']
        assert row['peak_kib']>=row['rss_kib']>=0
        assert len(row['tables'])==12
        for k,(r,m,wire,active,reserved,slots)in enumerate(row['tables']):
            assert 0<r<=slots and r<=m and 4+14*m==wire
            assert 0<active<=reserved
            if k<8:assert [r,m,wire,active]==obs[0]['tables'][k][:4]
        assert row['suffix'][3]<=7*min(4096,n)
        assert row['state'][3]==min(4096,n)
        assert row['copy'][1]<=64 and row['copy'][3]<=128
        assert row['copy'][6]==max(0,min(1024,n-8))
        assert row['copy'][9]<=row['copy'][6]
        assert sum(row[k]for k in ('forecast_ns','observe_ns','init_ns','profile_ns'))<=row['elapsed_ns']
def main(traces):
    files=check_file('SHA256SUMS')
    assert files=={p.name for p in D.iterdir()if p.is_file() and p.name!='SHA256SUMS'}
    assert check_file('SOURCE.sha256')<=files
    assert sha('ORIGINAL.sha256')=='9c22b1356284e06ecbf69082bd723d7ca8f905a27380185395bc889aba97baa3'
    for line in (D/'ORIGINAL.sha256').read_text().splitlines():
        original,label=line.split()
        raw=(D/('protocol_test.py' if label=='probe.py'else label)).read_bytes()
        if label=='compare.py':raw=raw.replace(b'protocol_test as probe',b'probe')
        assert sha256(raw).hexdigest()==original
    p=load('prefixes.json')
    assert p['source']==sha('SOURCE.sha256')=='dd2c0efabc87bd10b7e1510d763a5ba50987e16455b4b5604e2b7db7c567c607'
    assert p['old_register']=='bba75d5c7eb7d04d2bc825aa6fe452611d17d455793afa77d105a0c198f6bcd3'
    system=p['inventory']
    assert system['upstream']=='8923e2c3ef340a1fde822f59c134edea14803079ed10a361e2c7e63628cf80a9'
    assert sum(f['bytes']for f in system['files'].values())==system['stored_bytes']
    assert system['files']['program']['bytes']==52
    assert p['protocol']['frames']==785 and p['protocol']['bytes']==784
    records=p['streams']
    timing=load('timing.json')
    assert set(records)==set(timing)=={'c','xml','standard','prose','switch'}
    assert len({z['initial']for z in records.values()})==1
    for name,z in records.items():
        assert z['sha256']==z['prefixes']['8192'] and z['max_norm_error']<1.e-10
        controls(timing[name])
        if traces:
            raw=(traces/(name+'.metrics')).read_bytes()
            assert len(raw)==20*8192 and sha256(raw).hexdigest()==z['metrics_trace']
            values=list(struct.iter_unpack('<dBBdBB',raw))
        for j,key in enumerate(NAMES):
            detail=z['methods'][key]
            assert detail['max_error']<1.e-11
            previous=(0.,0)
            for n in CUTS:
                metric=detail['points'][str(n)]
                validate_metric(metric,n)
                assert metric['nll']>previous[0] and 0<=metric['hits']-previous[1]<=2048
                previous=metric['nll'],metric['hits']
                if traces:
                    close(metric['nll'],math.fsum(row[3*j]for row in values[:n]))
                    assert metric['hits']==sum(row[3*j+1]for row in values[:n])
    for key in NAMES:
        for t in CUTS:
            aggregate=p['aggregate'][key][str(t)]
            validate_metric(aggregate,5*t)
            for field in ('hits','nll'):
                close(aggregate[field],sum(z['methods'][key]['points'][str(t)][field]for z in records.values()))
    print('Checked input identities, counts, cumulative losses and timing records')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    main(Path(sys.argv[1])if len(sys.argv)>1 else None)
