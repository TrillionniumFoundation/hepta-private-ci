"""Public numbered histories. Single-thread, offline, no raw examples or predictions in output."""
import argparse
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS',
            'VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key]='1'

if not __debug__:
    raise RuntimeError('run with assertions enabled')

from ledger import PINS, data, cohorts, canonical, contrast
from workers import Workers
from route import History, run

HERE = Path(__file__).resolve().parent
PROTOCOL = '8f156e271ff74645b4df9bcb210d4dff15e073b45119c96d9deb16209a68266d'
HIA = 'research/hcsn_rolehia_20261229/'
FIELD = 'research/hcsn_intent_check_20261228/field_check.py'
SOURCES = {
    HIA+'native.py':'25f5e7cdf6f51635ccfb0a3c4d7a2f2af6549fa0739273117405947d915fac07',
    HIA+'conditional_retry.hepta':'19472be9eda00190f6f5d185da041e5134bfdf3784ee96e66d6a08c3d2ed93ca',
    HIA+'ordered_counts.hepta':'0f25366e3bb474df2e206700b9bec8cbed1e6867b1a0b8b4327340fbb40f0587',
    HIA+'role_vectors.hepta':'4419d04633a49d5e451e145c8e4b051af04dc29ecb11dfaf34e25ac51e49f162',
    FIELD:'50999aec22ad086723275895ae0031b59f6fa39b8a22f68c2be499caf32afb9f',
}


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem,path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def assess(repo,src,patch,tmp):
    assert sha256((HERE/'PROTOCOL_ZH.md').read_bytes()).hexdigest()==PROTOCOL
    for key,pin in SOURCES.items():
        assert sha256((repo/key).read_bytes()).hexdigest()==pin
    native = load(repo/HIA/'native.py').Offline(tmp)
    front = load(repo/FIELD)
    workers = Workers(front,repo,patch)
    catalog,streams,judge = data(src,front.tokens)
    initial,evaluation,split = cohorts(workers,streams)
    scope = sha256(canonical([PROTOCOL,PINS,SOURCES,workers.pins,split])).hexdigest()
    args = (native,workers,streams,catalog,judge)
    collected,collect_report = run(*args,initial,scope,'collect',13)
    history = History.freeze(collected,scope)
    assert history.valid(scope) and not history.valid(scope+'-other')
    reports = {'history':collect_report}
    ledgers = {}
    comparisons = {}
    for policy,budget in [('A_once',13),('B_once',13),('ordered',13),('ordered',4),
        ('ordered',7),('unbound',13),('missing',13),('always',13),('always',4),('always',7)]:
        h = history if policy in ('ordered','unbound','missing') else None
        tag = policy+'_'+str(budget)
        ledgers[tag],reports[tag] = run(*args,evaluation,scope,policy,budget,h)
    for control in ('unbound_13','missing_13'):
        assert ledgers[control].events==ledgers['A_once_13'].events
    for k in (4,7,13):
        target = 'ordered_'+str(k)
        for c in ('A_once_13','B_once_13','always_'+str(k)):
            comparisons[target+' vs '+c]=contrast(ledgers[target],ledgers[c])
        assert ledgers[target].events.items()<=ledgers['always_'+str(k)].events.items()
    assert history.valid(scope)
    for tag,branch in workers.stats.items():
        assert branch['physical_reads']==sum(r['physical_inputs'][tag] for r in reports.values())
    controls = [row['conditional'] for branch in reports.values()
                for row in branch['routing'] if row['conditional'] is not None]
    meta = dict(scope_sha256=scope,protocol_sha256=PROTOCOL,public_blobs=PINS,
                worker_sources=workers.pins,controller_sources=SOURCES,
                compiled=native.info,split=split,history_sha256=history.sha,
                history_counts=history.rows[1:],execution=workers.stats,
                native_role_rows=sum(r['scheduled_rows'] for r in reports.values()),
                dual_checks=sum(x['joint_equal_rows'] for x in controls))
    return dict(meta=meta,reports=reports,paired=comparisons)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('banking_data',type=Path)
    p.add_argument('patch',type=Path)
    p.add_argument('--emit',type=Path)
    a=p.parse_args()
    with TemporaryDirectory(dir=HERE) as tmp:
        output = assess(a.repo.resolve(),a.banking_data,a.patch,tmp)
    data = (json.dumps(output,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    if a.emit:
        a.emit.write_bytes(data)
    else:
        assert data==(HERE/'evidence.json').read_bytes()
    print(sha256(data).hexdigest())


if __name__=='__main__':
    main()
