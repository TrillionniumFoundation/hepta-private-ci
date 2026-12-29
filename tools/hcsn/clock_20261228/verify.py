"""Cross-check saved measurements, program identities and rational bounds without Hepta."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from bounds import certify


def check(ok, label):
    if not ok:
        raise ValueError(label)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def verify(r, repo):
    t = Path(__file__).resolve().parent
    def obj(name):
        return json.loads((r/name).read_bytes())
    bounds, runs, latency = obj('BOUNDS.json'),obj('RESULTS.json'),obj('LATENCY.json')
    stack = list(map(json.loads,(r/'STACK.jsonl').read_text().splitlines()))
    check(bounds==certify(),'integer proof')
    check(runs['passed'] and runs['tests']['negative']==43 and runs['tests']['edge']['cases']==580,'qualification')
    check(max(runs['tests']['finite']['errors']) < 1e-5 and max(runs['tests']['edge']['peak'])<1e-4,'edge')
    check(digest(t/'latency.py')==latency['checker_sha256'],'latency script')
    for name,h in runs['sources'].items():
        check(digest(t/name)==h,name)
    originals = repo/'tools/hcsn'
    check(digest(originals/'renewal_theorem_20261228/flow.py') == runs['real_reference_sha256'],'reference')
    pins = {p['size']:p for p in map(json.loads,
            (repo/'research/hcsn_internal_edit_20261228/build.jsonl').read_text().splitlines())}
    cores = {}
    def build(src, log):
        check(log['source_sha256']==digest(src),str(src))
        if 'second_core' in log:
            check(log['core_sha256']==log['second_core'],'frontends')
        pair = (log['core_sha256'],log['artifact_sha256'])
        check(cores.setdefault(src.name,pair)==pair,'different builds')
    for name,log in runs['builds'].items():
        build(t/(name+'.hepta'),log)
    for name,log in zip(['q29_stream','q29_jet'],latency['new'],strict=True):
        build(t/(name+'.hepta'),log)
    old = originals/'renewal_evidence_20261228'
    for name,log in latency['legacy'].items():
        build(old/(name+'.hepta'),log)
    build(old/'q24_renewal.hepta',latency['legacy_state'])
    pairs = 0
    check([(x['steps'],x['width']) for x in runs['cases']]==[
          (1048576,1),(65537,7),(257,1024),(129,2048),(127,2560),(32,4096),(8,8192)],'cases')
    for x in runs['cases']:
        check(x['integer_recurrence_equal'] and x['split_equal'] and x['forward_equal'],'word check')
        check(x['pairs']==x['steps']*x['width'],'coverage')
        check(max(x['peak'])<1e-4 and all(0<=v<=w+1e-11 <= y+1e-11 for v,w,y in
              zip(x['peak'],x['scaled_conditional_bound'],x['conditional_bound'],strict=True)),'error')
        check(x['peak'][0] < bounds['upper']['arbitrary_length_state'] and
              x['peak'][4] < bounds['upper']['arbitrary_length_mix'],'profile')
        pairs += x['pairs']
    check(runs['main_pairs']==pairs==2556423 and runs['max_rss_kib']<1024**2,'resources')
    check(len(latency['rows'])==8,'timing shapes')
    for row in latency['rows']:
        check(max(row['peak_abs'].values()) < 1e-4,'timing reference')
        for path in row['timings'].values():
            values = sorted(path['ns'])
            check(len(values)==21 and values[0]>0 and path['median_ns']==median(values)
                  and values[19]==path['p95_ns'],'timing quantiles')
    check([(x['size'],x['steps']) for x in stack]==[('0.1B',17),('0.5B',5),('1B',4)],'model cases')
    for x in stack:
        p = pins[x['size']]
        check(x['script_sha256']==digest(t/'stack.py') and x['passed'],'stack')
        check(x['parent']==p['parent'] and x['install']==p['manifest'],'body pin')
        for key,src in dict(jet=t/'q29_jet.hepta', rms=t/'q27_tangent.hepta',
                            residual=old/'q27_layers.hepta',linear=old/'q24_gemv.hepta').items():
            build(src,x['builds'][key])
        n,L,d = x['steps'],x['layers'],x['width']
        check(x['tensors']==8*L+16 and x['state_pairs']==n*d*L and x['max_rss_kib']<1024**2,'shape')
        check(x['q24_dot_rows']==2*n*((4*L+1)*d+28)
              and x['q24_products']+x['q24_dot_rows']==2*n*x['scalars'],'all rows')
        check(set(x['heads'])=={'PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN'},'heads')
        check(max([v for head in x['heads'].values() for k,v in head.items() if k!='peak_real_jvp']
              +x['maximum_state_error']+x['maximum_hidden_error'])<1e-4,'stack tolerance')
    return dict(offline_check=True, saved_builds=len(cores), short_model_totals={
                k:sum(x[k] for x in stack) for k in ('tensors','q24_dot_rows','q24_products','state_pairs')},
                separate_sequence_pairs=pairs, reran_native=False)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('results',type=Path)
    parser.add_argument('repo',type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.results,args.repo),sort_keys=True))
