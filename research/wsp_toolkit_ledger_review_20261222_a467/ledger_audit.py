"""Reconcile released paper ledger and machine-readable summary, without reruns."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import re
import statistics
import time

ROOT=Path(__file__).resolve().parent
UP=ROOT/'upstream'


def model_name(value):
    name=value.lower()
    if 'sonnet' in name:return 'Sonnet 5.5'
    if 'haiku' in name:return 'Haiku 5.5'
    if 'astra' in name:return 'gpt-6-astra'
    raise ValueError('unmapped model: '+value)


def key(row):
    return row['task'],row['model'],row['arm'],row['rep']


def main():
    cpu,wall=time.process_time(),time.monotonic()
    master=json.loads((UP/'results/paper2_master_summary.json').read_text())
    source=master['runs']
    assert master['n_runs']==len(source)
    machine=[]
    for row in source:
        assert row['seed']==0
        machine.append(dict(task=row['task'],model=model_name(row['model']),arm=row['arm'],
            rep=int(row['sample']),score=float(row['s_wb_eff']),run_id=row['run_id'],
            verify_ok=row['verify_ok'],quarantined=row['quarantined'],
            verified_calls=int(row['telemetry'].get('verified_'+row['arm']+'_calls',0))))
    ledger=[]
    text=(UP/'paper/appendix_ledger_table.tex').read_text()
    for line in text.splitlines():
        if not line.startswith('\\texttt{TR'):
            continue
        fields=[f.strip() for f in line.removesuffix('\\\\').split(' & ')]
        assert len(fields)==10,(len(fields),line)
        unwrap=lambda x:re.fullmatch(r'\\texttt\{([^}]+)\}',x).group(1)
        calls=re.fullmatch(r'(\d+)/(\d+) \(([YN])\)',fields[8])
        ledger.append(dict(task=unwrap(fields[0]),model=model_name(fields[1]),arm=unwrap(fields[2]),
            rep=int(fields[3].removeprefix('r')),score=float(fields[4]),
            wall_s=None if fields[5]=='TO' else float(fields[5]),
            verified_calls=int(calls.group(1)) if calls else 0,
            raw_calls=int(calls.group(2)) if calls else None,status=fields[9]))
    lm,mm={key(r):r for r in ledger},{key(r):r for r in machine}
    assert len(lm)==len(ledger),'duplicate TeX ledger key'
    assert len(mm)==len(machine),'duplicate machine summary key'
    missing=[lm[k] for k in sorted(lm.keys()-mm.keys())]
    extra=[mm[k] for k in sorted(mm.keys()-lm.keys())]
    mismatches=[]
    for k in sorted(lm.keys()&mm.keys()):
        a,b=lm[k],mm[k]
        if abs(a['score']-b['score'])>0.000051 or a['verified_calls']!=b['verified_calls']:
            mismatches.append(dict(key=k,ledger=a,machine=b))
    completed=[r for r in ledger if not r['status'].startswith('TIMEOUT') and r['status']!='TO']
    adoption={}
    for arm in ('sdk','cli','mcp'):
        rows=[r for r in completed if r['arm']==arm]
        adoption[arm]=dict(completed=len(rows),positive_calls=sum(r['verified_calls']>0 for r in rows),
            positive_calls_fraction=sum(r['verified_calls']>0 for r in rows)/len(rows),
            quarantined=sum(r['status'].startswith('QUAR') for r in rows),
            zero_calls=[{k:r[k] for k in ('task','model','rep','score','status')}
                        for r in rows if r['verified_calls']==0])
    loop=[r for r in ledger if r['task']=='TR02-LOOP-003' and r['model']=='Sonnet 5.5' and r['arm']=='cli']
    post=[r for r in loop if r['rep'] in (2,3)]
    def stats(rows):
        return dict(n=len(rows),mean=statistics.mean(r['score'] for r in rows),
            sample_sd=statistics.stdev(r['score'] for r in rows) if len(rows)>1 else None,
            values=[r['score'] for r in rows],source_precision_decimal_places=4)
    file_schemas=[]
    for path in sorted((UP/'results/runs').glob('*.json')):
        obj=json.loads(path.read_text())
        rows=obj if isinstance(obj,list) else [obj]
        file_schemas.append(dict(file=path.name,root_type=type(obj).__name__,records=len(rows),
            first_keys=sorted(rows[0]) if rows and isinstance(rows[0],dict) else [],
            rows_with_direct_outcome=sum(isinstance(r,dict) and any(
                k in r for k in ('s_wb_eff','s_wb_raw','verify_ok','returncode','rc','stdout_tail','result')) for r in rows)))
    inputs={str(p.relative_to(UP)):{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in [UP/'results/paper2_master_summary.json',UP/'paper/appendix_ledger_table.tex',
                      UP/'paper/main.tex',*sorted((UP/'results/runs').glob('*.json'))]}
    result=dict(schema='wsp-toolkit.released-ledger.audit.v1',
        upstream_commit='ca2afba7a241038b22952af3921e6131fb4e285f',
        master_count=len(machine),ledger_count=len(ledger),
        master_models=dict(Counter(r['model'] for r in machine)),
        ledger_models=dict(Counter(r['model'] for r in ledger)),
        ledger_statuses=dict(Counter(r['status'] for r in ledger)),
        master_verified=sum(r['verify_ok'] for r in machine),
        master_quarantined=sum(r['quarantined'] for r in machine),
        missing_from_machine_summary=missing,extra_in_machine_summary=extra,
        score_or_call_mismatches=mismatches,adoption=adoption,
        loop_sonnet_cli_all_replicates=stats(loop),loop_sonnet_cli_post_fix=stats(post),
        haiku_loop_tool_rows=[r for r in ledger if r['model']=='Haiku 5.5'
            and r['task'].startswith('TR02-LOOP') and r['arm'] in ('sdk','cli','mcp')],
        released_run_file_schemas=file_schemas,inputs=inputs,
        new_model_runs=0,new_API_calls=0,external_claims_independently_reproduced=False,
        CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-wall)
    raw=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()
    with (ROOT/'LEDGER_AUDIT.json').open('xb') as f:f.write(raw)
    print(json.dumps({k:result[k] for k in ('master_count','ledger_count','ledger_statuses',
        'master_models','ledger_models','loop_sonnet_cli_all_replicates','loop_sonnet_cli_post_fix')}))
    print(json.dumps({'missing':len(missing),'extra':len(extra),'mismatches':len(mismatches),
        'CPU_seconds':result['CPU_seconds'],'result_sha256':hashlib.sha256(raw).hexdigest()}))


if __name__=='__main__':
    main()
