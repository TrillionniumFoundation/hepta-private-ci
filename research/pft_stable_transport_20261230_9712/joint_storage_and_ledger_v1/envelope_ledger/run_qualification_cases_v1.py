"""One frozen synthetic qualification invocation, including three local CLIs."""
import hashlib
import json
from pathlib import Path
import resource
import sys
import time
from test_ledger_math_v1 import SECTIONS
from test_ledger_cli_v1 import real_cli_cases,CLI_RECEIPTS
from qualification_common import COUNTS,TRACES

ROOT=Path(__file__).resolve().parent


def source_identities():
    freeze=json.loads((ROOT/'ENVELOPE_LEDGER_FREEZE_V1.json').read_text())
    result={}
    for name,record in freeze['files'].items():
        data=Path(record['path']).read_bytes()
        result[name]=dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
        assert result[name]['bytes']==record['bytes'] and result[name]['sha256']==record['sha256']
    return result


def main():
    started,cpu=time.perf_counter(),time.process_time()
    before=source_identities()
    results=[]
    for name,fn in SECTIONS+[('real_cli_three_cases',real_cli_cases)]:
        stamp=time.perf_counter()
        try:results.append(dict(name=name,status='passed',details=fn(),wall_seconds=time.perf_counter()-stamp))
        except Exception as exc:results.append(dict(name=name,status='failed',error_type=type(exc).__name__,
                                                    error=str(exc),wall_seconds=time.perf_counter()-stamp))
    after=source_identities()
    passed=before==after and all(r['status']=='passed' for r in results)
    child_usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    report=dict(schema='hepta.affine-ledger.synthetic-qualification.v1',status='passed' if passed else 'failed',
                sections=results,counts=COUNTS,traces=TRACES,cli_receipts=CLI_RECEIPTS,
                source_identities_before=before,source_identities_after=after,
                measured_qualification_wall_seconds=time.perf_counter()-started,
                measured_qualification_self_cpu_seconds=time.process_time()-cpu,
                measured_cli_children_cpu_seconds=child_usage.ru_utime+child_usage.ru_stime,
                cli_children_peak_rss_kib=child_usage.ru_maxrss,python=sys.version,
                actual_npz_reads=0,actual_candidate_constructions=0,model_forwards=0,
                network_distributed_experiments=0,optimizer_calls=0,
                all_message_orders_guaranteed_under_finite_caps=False)
    print(json.dumps(report,sort_keys=True,indent=2,allow_nan=False))
    return 0 if passed else 1


if __name__=='__main__':raise SystemExit(main())
