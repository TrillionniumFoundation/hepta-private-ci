"""Check that each paired intervention starts from exactly the primary transcript predictions."""
from pathlib import Path
from hashlib import sha256
import sys,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_transfer import audit as A
from dialogue_transfer.audit import check

PINS={
    "PROBE_LOCK": "9a402d4dfe73d6b23361a82bf72b568cf4c483af607c3d989e0e5f3b23423503",
    "PROBE_DECISIONS": "dfb238eb80c1ccf7378a00c83dbaee6c8bbca42e0e6fda306cbebed044f2d48e",
    "PROBE_RESULTS": "c829b433488db5ad9e2a914768a4aec8ed0c04539a9bfca3689487720072be7a"
}


def read(name):
    buf=(ROOT/(name+'.json')).read_bytes()
    check(sha256(buf).hexdigest()==PINS[name])
    v=json.loads(buf)
    check(v['authority']=='DENY_ALL' and v['executed'] is False)
    return v


def run():
    A.run()
    lock=read('PROBE_LOCK')
    primary=A.read('DECISIONS')['panels']
    summary=A.read('RESULTS')['panels']
    split=A.read('SPLIT')['inventory']
    check(A.PINS['LOCK']==lock['base'])
    for name,h in lock['sha256'].items():
        check(sha256((ROOT/name).read_bytes()).hexdigest()==h)
    ds=read('PROBE_DECISIONS')
    r=read('PROBE_RESULTS')
    check(ds['lock']==r['lock']==PINS['PROBE_LOCK'])
    check(ds['roster']==split['strict_id_hash'] and ds['transcripts']==split['strict_transcript_hash'])
    check(r['decisions']==PINS['PROBE_DECISIONS'])
    check(set(r['panels'])==set(ds['panels'])=={k for k in primary if k.endswith(('.complete','.entry'))})
    for name,group in r['panels'].items():
        j=ds['panels'][name]
        check(j['n']==primary[name]['n']==group['counts']['n'])
        check(j['original']==primary[name]['digest'])
        counts=group['counts']
        check(counts['paired_cross_follow']<=counts['with_cross']<=counts['with_history']<=counts['n'])
        mode='precise' if '.calendar.' in name else 'alias'
        out=group['report']
        a=out.get('all',{})
        cross=out.get('cross',{})
        check(out.get('all',{})==group['control'].get(mode,{}))
        check(a.get('n',0)==cross.get('n',0)+out.get('same_or_no_tag',{}).get('n',0))
        check(cross.get('n',0)==sum(out.get('cross_'+k,{}).get('n',0)
                                   for k in ('date','time','name','location')))
        check(cross.get('n',0)==sum(out.get('cross_'+k,{}).get('n',0)
                                   for k in ('correct','incorrect','missing_reference')))
        if name.endswith('.complete'):
            base=summary[name]['by'].get(mode,{})
            check(base.get('cross_rows',0)==cross.get('n',0))
            check(base.get('cross_right',0)==out.get('cross_correct',{}).get('n',0))
            check(base.get('old_rows',0)==a.get('n',0))
        for k,v in group['control'].items():
            check(v['n']==a['n'])
            check(v['follows']<=v['same_source_twice']<=v['n'])
            check(v['follows']<=v['changed']<=v['n'])
            if k=='literal':
                check(not (v['changed'] or v['collateral'] or v['flips_base']))
        print('paired',name,a.get('n',0),cross.get('n',0),cross.get('follows',0))


if __name__=='__main__':
    run()
