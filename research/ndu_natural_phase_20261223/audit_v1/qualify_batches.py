"""Focused synthetic eight-tree/acceptance tests; no producer or natural data."""
from copy import deepcopy
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback

import audit_batches as audit
from audit_codec import pair
import qualify_codec_tree as fixture


def encode(value, newline=True):
    return (json.dumps(value,sort_keys=True,separators=(',',':'))+('\n' if newline else '')).encode('ascii')


def endpoint(value):
    return dict(numerator=str(value.numerator),denominator=str(value.denominator))


def decimal(value):
    return D(value.numerator)/D(value.denominator)


def small_box(value):
    grid = 1 << 128
    scaled = F(value)*grid
    floor = scaled.numerator//scaled.denominator
    return F(floor-1,grid),F(floor+2,grid)


def build_fixture():
    raws, values = fixture.synthetic_media()
    files, base, mask = fixture.fixture(raws,values)
    packets, atoms = [], []
    for index in range(8):
        record = deepcopy(base)
        record['context_index'] = index
        target_values = values[:]
        if index >= 4:
            target_values[0] = tuple(b'NO')
            record['target_sha256'][0] = hashlib.sha256(b'NO').hexdigest()
            for payload in record['payloads']:
                if payload['mode'] == 'text':
                    payload['quality'] = ['0','1']
            for leaf in record['leaves']:
                reward = F(3,8)-F(*map(int,leaf['fee']))
                leaf.update(quality=['3','8'],reward=pair(reward),
                            reward_q32_raw=reward.numerator*((1 << 32)//reward.denominator))
        files['synthetic/tree_%02d.json' % index] = encode(record)
        packets.append(dict(index=index,mask_f32=mask,
            targets=[(True,v,'ok') for v in target_values],target_sha256=record['target_sha256']))
        atoms.extend(dict(count=leaf['count'],reward_q32_raw=leaf['reward_q32_raw'],
                          continuation_f64_bits='0000000000000000') for leaf in record['leaves'])
    interval_input = encode(dict(eta_f64_bits='3ff0000000000000',atoms=atoms),False)
    # Independent hand law: half G=1, half G=3/8; depth masses 192,156,676 / 1024.
    with localcontext() as context:
        context.prec = 120
        moment = sum(D(count)/D(2048)*(-decimal(g-F(charge,64))).exp()
            for g in (F(1),F(3,8)) for count,charge in ((192,10),(156,15),(676,19)))
        ce = -moment.ln()
        lo, hi = small_box(ce)
        partition = moment*decimal(F(5,64)).exp()
        pl, pu = small_box(partition)
        high_moment = sum(D(count)/D(1024)*(-decimal(F(1)-F(charge,64))).exp()
                          for count,charge in ((192,10),(156,15),(676,19)))
        mean_of_context_CEs = -high_moment.ln()-decimal(F(5,16))
        assert F(hi) < F(mean_of_context_CEs)-F(1,100)
    enclosed = dict(schema=audit.INTERVAL_SCHEMA,input_sha256=hashlib.sha256(interval_input).hexdigest(),
        atom_count=584,total_count=8192,eta_exact=endpoint(F(1)),grid_bits=192,
        work=dict(exp_terms=13120,exp_squares=292,log_terms=288),
        center=endpoint(F(5,64)),maximum=endpoint(F(54,64)),
        partition_interval=dict(lower=endpoint(pl),upper=endpoint(pu)),
        ce_interval=dict(lower=endpoint(lo),upper=endpoint(hi)),ce_width=endpoint(hi-lo),
        f64_point=None,interval_for_declared_exact_inputs=True,input_provenance_verified=False,
        population_error_bound=None,production_adopted=False,candidate_accepted=False)
    summary = dict(exact_expectations={k:pair(v) for k,v in dict(G=F(11,16),fee=F(1069,4096),
        reward=F(1747,4096),depth=F(377,256),text_invalid=F(0),text_empty=F(0),text_bytes=F(2)).items()},
        exact_modal_quality=[['1','2'],['1','1'],['1','1'],['1','1']],wall_seconds=0.0,
        calls=dict(initial=8,head=608,policy=72,advance=64,phase_rows=8))
    files['synthetic/interval_input.json'] = interval_input
    files['synthetic/interval.json'] = encode(enclosed)
    files['synthetic/summary.json'] = encode(summary)
    return files,packets,atoms,enclosed


def rejected(function):
    try:
        function()
    except (ValueError,KeyError):
        return
    raise AssertionError('Expected malformed synthetic batch to be rejected')


def checks(rows):
    def passed(name):
        rows.append(dict(case=name,passed=True))
    files,packets,atoms,enclosed = build_fixture()
    result = audit.verify_batch(files.__getitem__,'synthetic',packets)
    assert result['atom_count'] == 584 and result['total_count'] == 8192
    assert result['public_history_groups'] == 5 and result['payload_occurrences'] == 608
    assert result['exact_expectations']['G'] == ['11','16']
    assert result['exact_expectations']['fee'] == ['1069','4096']
    passed('heterogeneous_eight_context_law_exact_summary_and_nonaveraged_CE')
    altered = dict(files)
    altered['synthetic/interval_input.json'] += b'\n'
    rejected(lambda:audit.verify_batch(altered.__getitem__,'synthetic',packets))
    passed('semantically_equal_but_newline_changed_interval_input_rejected')
    rejected(lambda:audit.verify_batch(files.__getitem__,'synthetic',list(reversed(packets))))
    passed('original_packet_order_required')
    altered = dict(files)
    record = json.loads(altered['synthetic/tree_01.json'])
    record['policy_nodes'][1]['state_f32_hex'] = record['policy_nodes'][3]['state_f32_hex']
    record['policy_nodes'][2]['state_f32_hex'] = record['policy_nodes'][3]['state_f32_hex']
    altered['synthetic/tree_01.json'] = encode(record)
    rejected(lambda:audit.verify_batch(altered.__getitem__,'synthetic',packets))
    passed('per_batch_shared_history_detects_cross_context_actor_conflict')
    altered = dict(files); summary = json.loads(altered['synthetic/summary.json'])
    summary['exact_expectations']['G'] = ['1','1']
    altered['synthetic/summary.json'] = encode(summary)
    rejected(lambda:audit.verify_batch(altered.__getitem__,'synthetic',packets))
    passed('summary_cannot_omit_the_four_lower_quality_contexts')
    modifications = [
        ('input_hash',lambda d:d.update(input_sha256='0'*64)),
        ('eta',lambda d:d.update(eta_exact=endpoint(F(2)))),
        ('support_center',lambda d:d.update(center=endpoint(F(0)))),
        ('support_maximum',lambda d:d.update(maximum=endpoint(F(1)))),
        ('width',lambda d:d.update(ce_width=endpoint(F(0)))),
        ('atom_total',lambda d:d.update(total_count=8191)),
        ('grid',lambda d:d.update(grid_bits=256)),
        ('false_interval',lambda d:d.update(ce_interval=dict(lower=endpoint(F(5,64)),
            upper=endpoint(F(5,64))),ce_width=endpoint(F(0))))]
    for name,change in modifications:
        modified = deepcopy(enclosed); change(modified)
        rejected(lambda:audit.interval_binding(atoms,files['synthetic/interval_input.json'],modified))
        passed('interval_'+name+'_mismatch_rejected')
    for raw in (b'{"x":1,"x":2}',b'{"x":NaN}',b'{"x":1e999}'):
        rejected(lambda raw=raw:audit.parse(raw))
    rejected(lambda:audit.endpoint(dict(numerator='2',denominator='4')))
    rejected(lambda:audit.endpoint(dict(numerator='1',denominator='0')))
    passed('duplicate_nonfinite_and_noncanonical_rational_rejected')
    old = dict(lower=F(1,2),upper=F(1,2))
    for deviation in (-F(1,1 << 40),F(0),F(1,1 << 40)):
        difference = F(1,1 << 32)+deviation
        new = dict(lower=F(1,2)+difference,upper=F(1,2)+difference)
        saved = dict(new_minus_old_quantized_ce_lower=pair(difference),
            required_unquantized_margin=['1',str(1 << 32)],strictly_accepted=deviation>0,
            unquantized_ce_gain_lower=pair(deviation))
        checked = audit.verify_improvement(old,new,saved)
        assert checked['strictly_accepted'] is (deviation > 0)
        bad = dict(saved,strictly_accepted=not saved['strictly_accepted'])
        rejected(lambda:audit.verify_improvement(old,new,bad))
    passed('strict_acceptance_below_at_above_threshold_and_boolean_tampering')
    assert not any(n in sys.modules for n in ('torch','numpy','scipy','neural_media_tree',
                                             'neural_media_codecs','empirical_entropic_interval'))
    passed('no_producer_scientific_dependencies_or_real_bank_imported')


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--output',required=True)
    destination = Path(parser.parse_args().output)
    if destination.exists():
        raise FileExistsError('Retain every prior synthetic qualification receipt')
    started, rows, error = time.monotonic(), [], None
    try:
        checks(rows)
    except BaseException as caught:
        error = dict(type=type(caught).__name__,message=str(caught),
            frames=[dict(file=Path(f.filename).name,line=f.lineno,function=f.name)
                    for f in traceback.extract_tb(caught.__traceback__)])
    root = Path(__file__).resolve().parent
    names = ('audit_batches.py','qualify_batches.py','audit_codec.py','audit_tree.py',
             'audit_interval.py','qualify_codec_tree.py')
    report = dict(schema='natural-phase-independent-batch-synthetic-qualification-v1',
        passed=error is None,checks=len(rows),results=rows,error=error,
        sources={n:dict(bytes=len((root/n).read_bytes()),sha256=hashlib.sha256((root/n).read_bytes()).hexdigest())
                 for n in names},elapsed_seconds=time.monotonic()-started,python=platform.python_version(),
        natural_bank_or_outputs_read=False,producer_imported=False,scientific_dependencies_imported=False,
        reference='Heterogeneous synthetic two-quality law, three hand-derived depth masses, 120-digit Decimal exp/ln',
        scope='Independent reader interface/arithmetic checks, not a model-quality or training experiment.')
    with destination.open('x') as handle:
        json.dump(report,handle,sort_keys=True,indent=2); handle.write('\n')
    print(json.dumps({k:report[k] for k in ('passed','checks','error','elapsed_seconds')},sort_keys=True))
    return 0 if error is None else 1


if __name__ == '__main__':
    raise SystemExit(main())
