"""All finite A/B ACT bounds under the archived arithmetic and exact-budget contract."""
from pathlib import Path
from fractions import Fraction as F
from hashlib import sha256
import json, os, resource, signal, sys, time, zipfile

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True


def pin(raw):
    return {'bytes':len(raw),'sha256':sha256(raw).hexdigest()}


def frac(value):
    return F(int(value['numerator']),int(value['denominator']))


def encode(value):
    if isinstance(value,F):
        return {'numerator':str(value.numerator),'denominator':str(value.denominator)}
    if isinstance(value,dict):
        return {k:encode(v) for k,v in value.items()}
    if isinstance(value,list):
        return [encode(v) for v in value]
    return value


def main():
    start,cpu = time.perf_counter(),time.process_time()
    protocol_raw = (HERE/'PROTOCOL.json').read_bytes()
    protocol = json.loads(protocol_raw)
    assert pin(Path(__file__).read_bytes()) == protocol['source']
    assert pin((HERE/'reference/bound.py').read_bytes()) == protocol['bound_source']
    resource.setrlimit(resource.RLIMIT_CPU,(30,32))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    signal.alarm(40)
    sys.path.insert(0,str(HERE/'reference'))
    import bound
    raw = Path(protocol['geometry_path']).read_bytes()
    assert pin(raw) == protocol['geometry']
    geometry = json.loads(raw)
    archive_path = Path(protocol['noop_path'])
    assert pin(archive_path.read_bytes()) == protocol['noop_archive']
    with zipfile.ZipFile(archive_path) as z:
        manifest = json.loads(z.read('SOURCE_MANIFEST.json'))
        assert len(z.namelist()) == len(set(z.namelist())) == 20
        assert set(z.namelist()) == set(manifest['files']) | {'SOURCE_MANIFEST.json'}
        for name,p in manifest['files'].items():
            assert pin(z.read(name)) == p
        noop = json.loads(z.read('results/RESULT.json'))
        assert noop['all_72_noop_word_equal'] and noop['parameter_words_unchanged']
        w = z.read('results/BASE_ACT_WEIGHT.private.f32le')
        b = z.read('results/CHILD_B.private.f32le')
        h = z.read('results/ACT256.private.f32le')
        s = z.read('results/BASE_LOGITS.private.f32le')
    threshold = frac(geometry['ideal_threshold_interval'][0])
    temperature = frac(geometry['temperature'])
    block = w[:256]+w[1024:1280]
    original_b_l1 = sum(map(abs,bound.f32_words(b)),F())
    expected_extra = (1+bound.U)**2*(2*bound.FMAX-original_b_l1)*128*bound.SIGMA/(1-128*bound.U)
    exact,summaries = [],[]
    for case in geometry['cases']:
        radius = frac(case['machine_total_base_radius_upper'])
        rows = []
        for i,old in enumerate(case['rows']):
            result = bound.margin_bound(weight_block=block,features=h[i*1024:i*1024+256],base_logits=s[i*8:i*8+8],merged_radius=radius,factor_b=None)
            maximum = result['margin_change_upper']
            fixed = frac(old['conditional_F32_unprotected_superset']['margin_change_upper'])
            assert maximum-fixed == expected_extra and expected_extra > 0
            logits = bound.f32_words(s[i*8:i*8+8])
            gap = logits[0]-logits[1]
            assert gap == frac(old['base_gap'])
            low,high = gap-maximum,gap+maximum
            target = old['target']
            raw_excluded = None if target is None else (high<0 if target==0 else low>=0)
            covered_low,covered_high = max(low,-10*temperature),min(high,10*temperature)
            rows.append({'index':i,'target':target,'lower':low,'upper':high,
                         'raw_target_excluded':raw_excluded,
                         'ideal_v2_ACT_excluded':covered_low>covered_high or covered_high<threshold,
                         'ideal_ACT_deficit_lower':threshold-high,
                         'max_margin_change':maximum,'factor_B_l1_upper':result['factor_B_l1_upper']})
        act = rows[32:]
        summaries.append({'reference':case['reference']['name'],'ACT_rows':40,
                          'raw_target_excluded':sum(x['raw_target_excluded'] for x in act),
                          'ideal_v2_ACT_excluded':sum(x['ideal_v2_ACT_excluded'] for x in act),
                          'lower_gap_min_approx':float(min(x['lower'] for x in act)),
                          'upper_gap_max_approx':float(max(x['upper'] for x in act)),
                          'minimum_ideal_ACT_deficit_approx':float(min(x['ideal_ACT_deficit_lower'] for x in act))})
        exact.append({'reference':case['reference']['name'],'merged_radius_upper':radius,'rows':rows})
    exact_raw = (json.dumps(encode({'schema':'hepta.act-variable-factor-bound-exact.v1','cases':exact,'universal_B_extra_bound':expected_extra}),sort_keys=True,indent=2)+'\n').encode()
    with (HERE/'EXACT.private.json').open('xb') as f:
        f.write(exact_raw)
    result = {'schema':'hepta.act-variable-factor-bound-result.v1','status':'completed_conditional_math_only',
              'source':protocol['source'],'protocol':pin(protocol_raw),'geometry':protocol['geometry'],
              'noop_archive':protocol['noop_archive'],'exact':pin(exact_raw),'cases':summaries,
              'universal_B_extra_bound_approx':float(expected_extra),
              'counts':{'bound_calls':144,'new_head':0,'new_decoder':0,'backward':0,'candidates':0,'native':0,'new_labels':0},
              'scope':protocol['scope'],'wall_seconds':time.perf_counter()-start,'CPU_seconds':time.process_time()-cpu}
    with (HERE/'RESULT.json').open('x') as f:
        json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    signal.alarm(0)
    print(json.dumps({'status':result['status'],'cases':summaries,'extra_bound':float(expected_extra),'wall_seconds':result['wall_seconds'],'CPU_seconds':result['CPU_seconds']}))


if __name__ == '__main__':
    main()
