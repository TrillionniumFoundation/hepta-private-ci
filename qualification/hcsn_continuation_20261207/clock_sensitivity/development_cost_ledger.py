"""Account for retained development work without pretending missing timers are zero."""
import gzip
import hashlib
import json
from pathlib import Path


HERE = Path(__file__).parent


def load(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == '.gz' else raw)


def main():
    records = []

    def add(path, calls, fits, seconds, timing_scope, phase='development'):
        records.append({'source':str(path.relative_to(HERE)),
                        'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                        'phase':phase, 'retained_encoder_call_lower_bound':calls,
                        'head_fits':fits, 'measured_seconds_lower_bound':seconds,
                        'timing_scope':timing_scope})

    path = HERE/'evidence/raw_norm/EVALUATION.json.gz'
    value = load(path)
    add(path,value['hidden_calls'],0,value['seconds_after_imports'],'outer interval after imports')
    for name in ['local_midpoint_development','cayley_development','taylor_development',
                 'cubic_development','paired_development','second_development','half_euler_development']:
        path = HERE/'evidence'/name/'FIT.json.gz'
        value = load(path)
        add(path,value['encoder_calls'],value['head_fits'],value['seconds'],'recorded training/validation interval')
    for name in ['taylor_cache_audit','taylor_buffer_audit','cubic_cost_audit','paired_cost_audit',
                 'paired_control_audit','half_euler_native_audit']:
        path = HERE/'evidence'/name/'AUDIT.json.gz'
        value = load(path)
        calls = len(value['rows'])+len(value['paired_costs'])
        seconds = value.get('total_seconds_including_build')
        scope = 'outer interval including native build'
        if seconds is None:
            seconds = sum(row['encoder_seconds'] for row in value['rows'])
            seconds += sum(row['seconds'] for row in value['paired_costs'])
            scope = 'sum of separately timed encoder intervals; setup/analysis omitted'
        add(path,calls,0,seconds,scope)
    for name in ['midpoint','cayley_diagnostic','taylor_diagnostic','cubic_diagnostic','half_euler_diagnostic']:
        path = HERE/'evidence'/name/'RESULTS.json.gz'
        value = load(path)
        add(path,len(value['rows']),0,sum(row.get('encoder_seconds',row.get('seconds')) for row in value['rows']),
            'sum of short trajectory encoder intervals; setup/analysis omitted')
    for name in ['clock-native-microbenchmark-20261207.json','clock-native-fused-microbenchmark-20261207.json']:
        path = HERE/'evidence'/name
        value = load(path)
        add(path,len(value['rows']),0,sum(row['seconds'] for row in value['rows'])+value['build']['build_seconds'],
            'recorded timed encoders plus build; untimed reference/warmup work omitted')
    path = HERE/'remote_v1/result.json.gz'
    value = load(path)
    add(path,value['encoder_calls'],value['head_fits'],value['seconds'],'original Kaggle wrapper interval')
    for label in 'abc':
        path = HERE/f'remote_v2/training_receipts/train_{label}/result.json.gz'
        value = load(path)
        add(path,sum(row['encoder_calls'] for row in value['shards']),
            sum(row['head_fits'] for row in value['shards']),value['seconds'],
            'original Kaggle wrapper interval including validation/build and packaging','frozen_v2_training')
    totals = {phase:{'retained_encoder_call_lower_bound':sum(row['retained_encoder_call_lower_bound'] for row in records if row['phase']==phase),
                     'head_fits':sum(row['head_fits'] for row in records if row['phase']==phase),
                     'measured_seconds_lower_bound':sum(row['measured_seconds_lower_bound'] for row in records if row['phase']==phase)}
              for phase in ['development','frozen_v2_training']}
    output = {'records':records,'totals':totals,'sum_is_complete_resource_bill':False,
              'explicit_unmeasured_work':['preexisting raw-norm training before this continuation',
                  'cached readout/bound arithmetic and query-signal analysis',
                  'local mesh-defect and failed audit-harness work without an outer timer',
                  'coefficient/stencil profiling and untimed reference/warmup runs',
                  'source construction, validation tests outside recorded intervals, router waiting and all artifact transport'],
              'no_double_counting_note':'Each row uses either its outer interval or nested encoder intervals, never both.',
              'cost_interpretation':'Sum of observed intervals on heterogeneous hosts, not CPU-seconds or an inference benchmark.',
              'confirmation_costs_included':False,'human_designed_method_search_is_not_RSI':True}
    (HERE/'remote_v2/DEVELOPMENT_COSTS.json').write_text(json.dumps(output,indent=2)+'\n')
    print(json.dumps(totals,indent=2))


if __name__ == '__main__':
    main()
