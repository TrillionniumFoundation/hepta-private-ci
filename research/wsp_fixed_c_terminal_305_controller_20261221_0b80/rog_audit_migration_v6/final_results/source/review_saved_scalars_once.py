"""Read sealed scalar witnesses and completed audit outputs; never solve a policy."""
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import zipfile

ROOT = Path('/home/qian-qi/wsp0b80-fixedc305-rog-audit-migration-v6-20261221')
OUT = ROOT / 'saved_scalar_review_v1'
AGG_SHA = 'e218675191339e20c990476a74c2396ba7a0c69fc182dcc729d5a223c6f4e6ad'
START = time.monotonic()
READS = []
sys.set_int_max_str_digits(20000)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def jb(x):
    return (json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(',', ':'))+'\n').encode()


def read(path, expected=None):
    need(time.monotonic()-START < 15 and time.process_time() < 8, 'saved-scalar work bound')
    p = Path(path)
    need(p.is_file() and not p.is_symlink() and p.stat().st_size <= 4 << 20, 'bounded saved file')
    raw = p.read_bytes()
    if expected:
        need(pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}, 'saved raw pin')
    READS.append(dict(path=str(p), **pin(raw)))
    return raw


def frac(x):
    need(type(x) is str and len(x) <= 10000, 'bounded saved Fraction string')
    v = F(x)
    need(str(v) == x and max(abs(v.numerator).bit_length(), v.denominator.bit_length()) <= 16384,
         'canonical bounded Fraction')
    return v


def archive(raw, phase, index):
    z = zipfile.ZipFile(io.BytesIO(raw))
    report = json.loads(z.read('BATCH_RESULT.json'))
    need(report['phase'] == phase and report['batch_index'] == index and
         report['all_declared_cases_recorded'] is True, 'complete saved batch')
    need(set(z.namelist()) == {'BATCH_RESULT.json', *(r['member'] for r in report['cases'])},
         'saved output namespace')
    rows = []
    for r in report['cases']:
        data = z.read(r['member'])
        need(pin(data) == r['compressed'] and r['raw_json_bytes'] <= 8 << 20, 'saved case pin')
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as f:
            raw_case = f.read((8 << 20) + 1)
        need(len(raw_case) == r['raw_json_bytes'], 'bounded saved case expansion')
        row = json.loads(raw_case)
        need(row['index'] == r['index'] and row['case_id'] == r['case_id'], 'saved case axis')
        rows.append((row, pin(raw_case)))
    return report, rows


def main():
    for kind, values in ((resource.RLIMIT_CPU, (10, 11)),
                         (resource.RLIMIT_AS, (256 << 20, 256 << 20)),
                         (resource.RLIMIT_FSIZE, (2 << 20, 2 << 20)),
                         (resource.RLIMIT_NOFILE, (64, 64)), (resource.RLIMIT_CORE, (0, 0))):
        resource.setrlimit(kind, values)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15-os.nice(0))
    os.umask(0o077)
    OUT.mkdir(mode=0o700)
    agg_raw = read(ROOT/'aggregate_reconciled_once/RESULT.json')
    need(pin(agg_raw)['sha256'] == AGG_SHA, 'completed aggregate fixed pin')
    agg = json.loads(agg_raw)
    need(agg['all_worlds_audited'] and agg['all_candidates_optimal'], 'completed original axis')
    md = zipfile.ZipFile(io.BytesIO(read(ROOT/'DELIVERY_METADATA.zip')))
    ci = json.loads(md.read('CONSTRUCT_RECEIPT_INDEX.json'))
    a00 = json.loads(md.read('A00_RECEIPT_ITEM.json'))
    seal = json.loads(read(ROOT/'metadata/GLOBAL_SEAL.json', agg['candidate_global_seal']))
    summaries, records, cost, eta_count = [], [], [], 0
    for i, item in enumerate(ci['batches']):
        cr, candidates = archive(read(item['files']['result']['path'], item['files']['result']), 'construct', i)
        if i == 0:
            ar, audits = archive(read(a00['files']['result']['path'], a00['files']['result']), 'audit', i)
            audit_wrapper = {'origin':'formal_colab', 'full_elapsed_seconds':agg['formal_bindings'][0]['formal_full_elapsed_seconds']}
        else:
            job = ROOT/'jobs'/('audit_%02d' % i)
            expected = agg['local_bindings'][i-1]['result']
            ar, audits = archive(read(job/'work/FIXED_C_RESULT.zip', expected), 'audit', i)
            verified = json.loads(read(job/'VERIFIED.json', agg['local_VERIFIED_records'][i-1]))
            audit_wrapper = verified['actual_local_child_cost'] | {'origin':'local_supervised'}
        construct_status = json.loads(read(item['files']['remote_status']['path'], item['files']['remote_status']))
        construct_stdout = json.loads(read(item['files']['stdout']['path'], item['files']['stdout']))
        cost.append(dict(batch_index=i, construct_source_cpu_before_archive=cr['cpu_seconds_before_final_archive'],
            construct_source_wall_before_archive=cr['wall_seconds_before_final_archive'],
            construct_source_cpu_after_output=construct_stdout['cpu_seconds_after_output'],
            construct_source_wall_after_output=construct_stdout['wall_seconds_after_output'],
            construct_formal_elapsed=construct_status['finished_at']-construct_status['started_at'],
            audit_source_cpu_before_archive=ar['cpu_seconds_before_final_archive'],
            audit_source_wall_before_archive=ar['wall_seconds_before_final_archive'], audit_wrapper=audit_wrapper))
        need(len(candidates) == len(audits), 'fixed shared case axis')
        for (c, cp), (a, ap) in zip(candidates, audits):
            n = c['index']
            need(n == len(records) == a['index'] and c['case_id'] == a['case_id'], '305 saved axis')
            need(cp == seal['cases'][n]['expanded_json'] and
                 ap == agg['original_exact_per_root_results'][n]['expanded_json'], 'seal and audit byte identity')
            s = c['solution']
            need(c['outcome'] == s['status'] == 'OPTIMAL' and a['outcome'] == 'AUDITED', 'original qualification status')
            atoms = sorted({frac(r['fee'])+d for r in c['collection']['rows']
                for d in ((F(-1), F(0), F(1)) if r['can_commit'] else (F(0),))})
            witnesses = s['eta_witnesses']
            need(len(atoms) == s['eta_count'] == s['eta_completed'] == len(witnesses) and
                 [frac(w['eta']) for w in witnesses] == atoms, 'entire finite original loss support completed')
            need(c['alpha'] == '19/20' and c['zero_own_mass_default'] == 'STOP', 'frozen family rules')
            cap = frac(c['own_risk_cap'])
            need(cap == min(frac(c['own_baselines'][b]['cvar']) for b in ('e6','r3')), 'frozen two-baseline risk cap')
            feasible = []
            for w in witnesses:
                if w['feasible']:
                    need(frac(w['mean']) == frac(w['dual']) and frac(w['eta_risk']) <= cap,
                         'saved primal/dual equality and hinge feasibility')
                    feasible.append(frac(w['mean']))
                else:
                    need(frac(w['budget']) < frac(w['minimum_resource']), 'saved fixed-eta infeasibility scalar')
            upper = frac(s['upper_bound'])
            need(upper == frac(s['best']['mean']) == max(feasible) == frac(s['feasible_lower_bound']),
                 'saved maximum attained upper bound')
            own = a['laws']['learned']['chosen']
            need(frac(own['mean']) == upper and frac(own['cvar']) <= cap, 'exact audit equals own optimum')
            best_base = max(frac(c['own_baselines'][b]['mean']) for b in ('e6','r3'))
            laws = {}
            for law in ('learned','independent'):
                report = a['laws'][law]
                chosen = report['chosen']
                mean_bad = [b for b in ('e6','r3') if frac(chosen['comparisons'][b]['mean_delta']) < 0]
                risk_bad = [b for b in ('e6','r3') if frac(chosen['comparisons'][b]['cvar_delta']) > 0]
                need(report['root_gate'] == (not mean_bad and not risk_bad), 'saved root gate exact signs')
                laws[law] = dict(root_gate=report['root_gate'], mean_bad=mean_bad, risk_bad=risk_bad,
                    comparisons=chosen['comparisons'], mean=chosen['mean'], cvar=chosen['cvar'],
                    control_calls=chosen['control_calls'], own_zero_mass_here_positive=report['own_zero_mass_here_positive'])
            need(a['root_gate'] == all(v['root_gate'] for v in laws.values()), 'saved two-law gate')
            records.append(dict(index=n,case_id=c['case_id'],group=c['group'],split=c['split'],
                candidate_pin=cp,audit_pin=ap,eta_count=len(atoms),exact_own_optimum=str(upper),
                own_e6_mean=c['own_baselines']['e6']['mean'], own_r3_mean=c['own_baselines']['r3']['mean'],
                own_risk_cap=str(cap),margin_to_stronger_own_baseline=str(upper-best_base),
                fixed_family_joint_gate_impossible=(upper<best_base),laws=laws,root_gate=a['root_gate']))
            eta_count += len(atoms)
    need(len(records) == 305 and eta_count == 1044, 'completed saved axes')
    counts = {'joint_root_gate':sum(r['root_gate'] for r in records),
              'fixed_family_own_joint_gate_impossible':sum(r['fixed_family_joint_gate_impossible'] for r in records)}
    for law in ('learned','independent'):
        counts[law] = dict(root_gate=sum(r['laws'][law]['root_gate'] for r in records),
            mean_failure_union=sum(bool(r['laws'][law]['mean_bad']) for r in records),
            risk_failure_union=sum(bool(r['laws'][law]['risk_bad']) for r in records),
            both_mean_and_risk_failure=sum(bool(r['laws'][law]['mean_bad']) and bool(r['laws'][law]['risk_bad']) for r in records),
            zero_own_positive_audit_mass_worlds=sum(frac(r['laws'][law]['own_zero_mass_here_positive'])>0 for r in records))
    cost_summary = {key:sum(float(x[key]) for x in cost) for key in (
        'construct_source_cpu_before_archive','construct_source_wall_before_archive','construct_source_cpu_after_output',
        'construct_source_wall_after_output','construct_formal_elapsed','audit_source_cpu_before_archive','audit_source_wall_before_archive')}
    cost_summary['local289_waited_children_CPU'] = sum(x['audit_wrapper']['waited_children_user_CPU_delta']+
        x['audit_wrapper']['waited_children_system_CPU_delta'] for x in cost[1:])
    cost_summary['local289_child_wall_sum'] = sum(x['audit_wrapper']['wall_seconds'] for x in cost[1:])
    cost_summary['a00_formal_elapsed'] = cost[0]['audit_wrapper']['full_elapsed_seconds']
    result = dict(schema='fixed-c-completed-saved-scalars-review-v1', source=pin(Path(__file__).read_bytes()),
        original_aggregate=pin(agg_raw), counts=counts, cost_summary=cost_summary, cost_batches=cost,
        records=records, input_pins=READS, eta_support_completed=eta_count,
        prior_full_witness_verification_reused=True, new_LP_solves=0,new_DP=0,new_Actor=0,new_worlds=0,
        new_probability_or_loss_evaluations=0, source_static_proof_required=True,
        scope='scalar comparisons and complete stored-eta axis; no coefficient/path/PMF re-evaluation',
        CPU_seconds_before_output=time.process_time(),wall_seconds_before_output=time.monotonic()-START)
    raw = jb(result)
    need(len(raw) <= 2 << 20, 'complete scalar report cap')
    with (OUT/'RESULT.json').open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    final = dict(complete=True, result=pin(raw), counts=counts, cost_summary=cost_summary,
        post_fsync_CPU=time.process_time(),post_fsync_wall=time.monotonic()-START,
        science_repeated=False, original_gate_unchanged=True)
    print(jb(final).decode(), end='', flush=True)


if __name__ == '__main__':
    main()
