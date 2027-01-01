"""One frozen floor-Q64 rule; own seal precedes every independent scalar read."""
from fractions import Fraction as F
import gzip
import io
import os
from pathlib import Path
import resource
import sys
import time
import zipfile
import encodings.cp437

sys.dont_write_bytecode = True
sys.set_int_max_str_digits(20000)
BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import q64_common as c

Q = 1 << 64
TAU = F(1,20)


def tool_object(raw):
    x = c.unique(raw)
    if x.get('status') == 'fulfilled':
        x = x['value']
    c.need(x.get('isError') is not True, 'original non-error tool receipt')
    return x.get('structuredContent') or c.unique(x['content'][0]['text'])


def coefficient(row, eta):
    mu, fee, q = (c.parse(row[k]) for k in ('mass','fee','correct'))
    c.need(mu >= 0 and fee >= 0 and 0 <= q <= 1 and type(row['can_commit']) is bool,
           'saved allowed cell domain')
    stop = c.mul(mu, c.pos(c.sub(fee,eta)))
    if not row['can_commit'] or mu == 0:
        return mu, fee, q, F(0), F(0), stop
    c.need(q >= F(1,2), 'unchanged original direction')
    a = c.mul(mu,c.sub(c.mul(F(2),q),F(1)))
    commit = c.add(c.mul(q,c.pos(c.sub(c.sub(fee,F(1)),eta))),
                   c.mul(c.sub(F(1),q),c.pos(c.sub(c.add(fee,F(1)),eta))))
    d = c.mul(mu,c.sub(commit,c.pos(c.sub(fee,eta))))
    return mu, fee, q, a, d, stop


def quantize(saved, raw_pin):
    c.need(saved['outcome']=='OPTIMAL' and saved['alpha']=='19/20' and
           saved['zero_own_mass_default']=='STOP', 'sealed original candidate rules')
    solution = saved['solution']; best = solution['best']; rows = saved['collection']['rows']
    c.need(solution['status']=='OPTIMAL' and solution['eta_count']==solution['eta_completed'],
           'original complete solver status')
    c.need(0<len(rows)<=27 and len({r['key'] for r in rows})==len(rows), 'complete saved cell axis')
    x = [c.parse(s) for s in best['decisions']]
    c.need(len(x)==len(rows) and all(0<=v<=1 for v in x), 'complete saved decision axis')
    fractions = [i for i,v in enumerate(x) if 0<v<1]
    c.need(len(fractions)<=1 and fractions==best['fractional_cells'], 'unique saved fractional coordinate')
    eta, lam = c.parse(best['eta']), c.parse(best['lambda_value'])
    cap = c.parse(saved['own_risk_cap'])
    c.need(cap == min(c.parse(saved['own_baselines'][b]['cvar']) for b in ('e6','r3')),
           'original frozen risk cap')
    original_mean = c.parse(best['mean']); original_eta_risk = c.parse(best['eta_risk'])
    c.need(original_mean==c.parse(best['dual'])==c.parse(solution['upper_bound']) and
           c.parse(best['cvar'])<=original_eta_risk<=cap, 'saved original optimum and risk')
    mass, linear_mean, h0, used = F(0), F(0), F(0), F(0)
    epsilon, loss, reduction = F(0), F(0), F(0)
    controls, fractional = [], None
    for i,(row,xi) in enumerate(zip(rows,x)):
        mu,fee,q,a,d,stop = coefficient(row,eta)
        c.need(row['can_commit'] and mu>0 or xi==0, 'own-zero/STOP rule remains fixed')
        mass=c.add(mass,mu)
        linear_mean=c.add(linear_mean,c.add(-c.mul(mu,fee),c.mul(a,xi)))
        h0=c.add(h0,stop); used=c.add(used,c.mul(d,xi))
        c.pre(abs(xi.numerator).bit_length()+65,xi.denominator.bit_length())
        k=(Q*xi.numerator)//xi.denominator
        c.need(0<=k<=Q, 'exact integer floor range')
        x64=c.bounded(F(k,Q)); eps=c.sub(xi,x64)
        c.need(0<=eps<F(1,Q), 'uniform fixed-Q floor error')
        if i in fractions:
            c.need(mu>0 and row['can_commit'] and a>0 and d>0 and lam>0 and a==c.mul(lam,d),
                   'fractional own positive reduced-cost direction')
            c.need(c.parse(best['budget'])==c.parse(best['used_resource']), 'fractional resource tightness')
            epsilon=eps; loss=c.mul(a,eps); reduction=c.div(c.mul(d,eps),TAU)
            fractional=dict(cell_index=i,cell_key=row['key'],original_x=str(xi),floor_x=str(x64),
                epsilon=str(eps),mass=str(mu),correct=str(q),canonical_fee=str(fee),eta=str(eta),
                a=str(a),d=str(d),lambda_value=str(lam),own_mean_loss=str(loss),own_eta_risk_reduction=str(reduction))
        else:
            c.need(eps==0, 'only the original fractional cell may change')
        mode='always_submit' if k==Q else 'always_stop' if k==0 else 'uniform_u64_less_than_k'
        controls.append(dict(cell_index=i,cell_key=row['key'],mode=mode,
            k=str(k),k_lo_u32=None if k==Q else k&0xffffffff,
            k_hi_u32=None if k==Q else k>>32))
    c.need(mass==1 and linear_mean==original_mean and used==c.parse(best['used_resource']) and
           c.add(eta,c.div(c.add(h0,used),TAU))==original_eta_risk,
           'saved collection linear mean and fixed-eta identity')
    mean64=c.sub(original_mean,loss); risk64=c.sub(original_eta_risk,reduction)
    c.need(risk64<=original_eta_risk<=cap, 'own risk upper bound preserved')
    margins={b:c.sub(mean64,c.parse(saved['own_baselines'][b]['mean'])) for b in ('e6','r3')}
    own=dict(index=saved['index'],case_id=saved['case_id'],group=saved['group'],split=saved['split'],
        candidate_raw=raw_pin,original_fractional_cells=len(fractions),fractional=fractional,
        epsilon=str(epsilon),original_mean=str(original_mean),mean64_exact=str(mean64),
        original_eta_risk=str(original_eta_risk),eta_risk64_upper_bound=str(risk64),own_risk_cap=str(cap),
        own_mean_margins={b:str(v) for b,v in margins.items()},own_mean_gate=all(v>=0 for v in margins.values()),
        own_fixed_eta_risk_gate=True,own_actual_CVaR64_computed=False,actual_random_source_verified=False)
    return dict(index=saved['index'],case_id=saved['case_id'],candidate_raw=raw_pin,controls=controls),own


def main():
    for kind,limit in ((resource.RLIMIT_CPU,(30,31)),(resource.RLIMIT_AS,(512<<20,512<<20)),
                       (resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_NOFILE,(64,64)),
                       (resource.RLIMIT_CORE,(0,0))):
        resource.setrlimit(kind,limit)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    if os.nice(0)<15:os.nice(15-os.nice(0))
    os.umask(0o077)
    manifest_raw=(BASE/'INPUT_MANIFEST.json').read_bytes(); manifest=c.unique(manifest_raw)
    protocol_raw=(BASE/'PROTOCOL_FROZEN.json').read_bytes(); protocol=c.unique(protocol_raw)
    c.need(c.pin(manifest_raw)==protocol['input_manifest'], 'frozen input manifest identity')
    c.need(len(manifest['candidate_archives'])==20, 'complete original 20 candidate archives')
    for name,p in protocol['sources'].items():
        c.need(c.pin((BASE/name).read_bytes())==p,'frozen source byte identity')
    output=BASE/'output_once'; output.mkdir(mode=0o700)
    names=('START.json','Q64_CANDIDATES.json.gz','OWN_CHECKS.json.gz','SEAL.json','AUDIT.json.gz','END.json','STOPPED.json')
    c.WRITE_ALLOWED={str(output/n) for n in names}
    c.READ_ALLOWED={x['path'] for x in manifest['candidate_archives']} | {manifest['global_seal']['path'],
        manifest['aggregate_status']['path'],manifest['scalar_status']['path']}
    c.DEFERRED={manifest['deferred_scalar_result']['path'],manifest['deferred_scalar_log']['path']}
    sys.addaudithook(c.hook)
    current=None; sealed=None
    try:
        c.emit(output/'START.json',dict(protocol=c.pin(protocol_raw),input_manifest=c.pin(manifest_raw),
            source_only_was_unstarted_until_this_entry=True,Actor=0,DP=0,LP=0,RNG=0))
        for role in ('aggregate_status','scalar_status'):
            s=tool_object(c.read(manifest[role]))
            c.need(s['job_id']==manifest[role]['job_id'] and s['state']=='succeeded' and s['exit_code']==0 and
                   s['output_durable'] and s['output_complete'] and s['terminal_publication_confirmed'] and
                   not s['cancelled'] and not s['timed_out'], 'completed original authoritative prerequisite')
        seal=c.unique(c.read(manifest['global_seal']))
        c.need(seal['all_305_cases_sealed'] and seal['unknown_jobs']==[] and
               [r['index'] for r in seal['cases']]==list(range(305)), 'complete original candidate seal')
        choices=[]; own=[]
        for batch,ref in enumerate(manifest['candidate_archives']):
            c.need(ref['batch_index']==batch,'fixed original batch order')
            z=zipfile.ZipFile(io.BytesIO(c.read(ref)))
            report=c.unique(z.read('BATCH_RESULT.json'))
            c.need(report['phase']=='construct' and report['batch_index']==batch and
                   report['all_declared_cases_recorded'],'original construct report')
            c.need(set(z.namelist())=={'BATCH_RESULT.json',*(r['member'] for r in report['cases'])},
                   'complete output-only namespace')
            for r in report['cases']:
                current=r['index']; c.tick()
                c.need(current==len(choices) and r==seal['cases'][current]['record'],'global original case axis')
                raw=z.read(r['member']);c.need(c.pin(raw)==r['compressed'],'compressed candidate identity')
                with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f: expanded=f.read((8<<20)+1)
                c.need(len(expanded)==r['raw_json_bytes']<=8<<20 and
                       c.pin(expanded)==seal['cases'][current]['expanded_json'],'complete saved candidate bytes')
                saved=c.unique(expanded); c.need(saved['case_id']==r['case_id'],'saved case identity')
                cc,oo=quantize(saved,c.pin(expanded));choices.append(cc);own.append(oo)
        c.need(len(choices)==len(own)==305,'all original worlds including failures')
        candidate_body=dict(rule='floor(2^64*x)/2^64',Q=str(Q),worlds=305,cases=choices,
            candidate_global_seal=manifest['global_seal'],independent_scalars_read=False)
        candidate_pin=c.emit(output/'Q64_CANDIDATES.json.gz',candidate_body,True)
        own_pin=c.emit(output/'OWN_CHECKS.json.gz',dict(cases=own,independent_scalars_read=False),True)
        sealed=c.emit(output/'SEAL.json',dict(candidate=candidate_pin,own=own_pin,worlds=305,
            rule_not_selected_from_independent=True,first_independent_open_still_forbidden=True))
        # This is the only release of independent saved values. No choices may change below.
        c.PHASE='audit'
        log=tool_object(c.read(manifest['deferred_scalar_log']))
        c.need(log['job_id']==manifest['scalar_status']['job_id'] and log['stdout']['eof'] and
               log['stderr']['eof'] and log['stderr']['size']==log['stderr']['offset']==
               log['stderr']['next_offset']==0 and log['stderr']['bytes_hex']=='',
               'complete original scalar-review logs')
        stdout=bytes.fromhex(log['stdout']['bytes_hex'])
        c.need(len(stdout)==log['stdout']['size']==log['stdout']['next_offset'] and
               log['stdout']['offset']==0,'full original scalar stdout')
        result=c.unique(stdout)
        c.need(result['complete'] and result['result']=={k:manifest['deferred_scalar_result'][k]
                   for k in ('bytes','sha256')},'original scalar result/log binding')
        prior=c.unique(c.read(manifest['deferred_scalar_result']))
        c.need(prior['original_aggregate']==manifest['original_aggregate'],
               'same completed original mixed-origin aggregate')
        c.need([r['index'] for r in prior['records']]==list(range(305)),'saved audit scalar axis')
        audit=[]
        for oo,old in zip(own,prior['records']):
            c.need(oo['case_id']==old['case_id'] and oo['candidate_raw']==old['candidate_pin'],
                   'same original sealed candidate for deferred margins')
            eps=c.parse(oo['epsilon']);risk_error=c.mul(F(20),eps);channels={}
            for b in ('e6','r3'):
                p=old['laws']['independent']['comparisons'][b]
                gain=c.parse(p['mean_delta']);risk=c.parse(p['cvar_delta'])
                lo,hi=c.sub(gain,eps),c.add(gain,eps)
                rlo,rhi=c.sub(risk,risk_error),c.add(risk,risk_error)
                channels[b]=dict(original_mean_delta=str(gain),original_cvar_delta=str(risk),
                    mean64_delta_interval=[str(lo),str(hi)],cvar64_delta_interval=[str(rlo),str(rhi)],
                    mean_nonregression=('proved' if lo>=0 else 'disproved_by_bound' if hi<0 else 'unresolved'),
                    risk_nonregression=('proved' if rhi<=0 else 'disproved_by_bound' if rlo>0 else 'unresolved'))
            audit.append(dict(index=oo['index'],case_id=oo['case_id'],original_root_gate=old['root_gate'],
                original_own_family_impossible=old['fixed_family_joint_gate_impossible'],
                independent=channels,independent_exact_mean64_or_CVaR64_computed=False,
                own_mean_gate=oo['own_mean_gate'],original_independent_audit_pin=old['audit_pin']))
        c.need(c.pin(c.jb(candidate_body))==candidate_pin['raw'],'sealed thresholds remain byte-identical')
        strict={}
        for split in ('iid','ood'):
            rs=[r for r in own if r['split']==split]
            strict[split]={b:dict(worlds=len(rs),all_nonnegative=all(c.parse(r['own_mean_margins'][b])>=0 for r in rs),
                at_least_one_positive=any(c.parse(r['own_mean_margins'][b])>0 for r in rs)) for b in ('e6','r3')}
        audit_pin=c.emit(output/'AUDIT.json.gz',dict(cases=audit,own_split_sign_conditions=strict,
            no_cross_world_denominator=True,independent_unresolved_status_is_not_actual_failure=True,
            independent_disproved_by_bound_implies_strict_violation=True,
            independent_per_cell_distribution_not_available=True,Actor=0,DP=0,LP=0,PMF=0,RNG=0,native=0),True)
        c.emit(output/'END.json',dict(complete=True,worlds=305,seal=sealed,audit=audit_pin,
            fractional_worlds=sum(r['original_fractional_cells'] for r in own),
            changed_worlds=sum(c.parse(r['epsilon'])>0 for r in own),
            own_exact_mean_nonregression_worlds=sum(r['own_mean_gate'] for r in own),
            own_risk_upper_bounds_preserved=305,source_scalar_operations=c.OPS,
            max_preoperation_bits=c.MAX_PRE_BITS,open_log=c.OPEN_LOG,output_bytes_before_END=c.WRITTEN,
            CPU_before_END=time.process_time(),wall_before_END=time.monotonic()-c.START,
            external_price_registered=False,production_NDU=False,actual_uniform_word_source_verified=False,
            original_candidate_modified=False,original_305_protocol_modified=False,
            outer_terminal_success_required=True))
        print(c.jb(dict(complete=True,worlds=305,seal=sealed,audit=audit_pin,
            output_bytes=c.WRITTEN,CPU_after_fsync=time.process_time(),wall_after_fsync=time.monotonic()-c.START)).decode(),end='',flush=True)
        c.need(time.process_time()<30 and time.monotonic()-c.START<60,
               'resource limits through final stdout flush')
    except BaseException as exc:
        c.emit(output/'STOPPED.json',dict(complete=False,current_index=current,sealed=sealed,
            error_type=type(exc).__name__,error=str(exc)[:2048],no_retry=True,
            phase=c.PHASE,Actor=0,DP=0,LP=0,RNG=0,CPU=time.process_time(),wall=time.monotonic()-c.START))
        raise


if __name__=='__main__':
    main()
