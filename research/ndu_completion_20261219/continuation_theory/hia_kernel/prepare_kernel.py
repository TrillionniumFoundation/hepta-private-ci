"""Freeze a bounded HIA utility/floor gate and independent integer fixtures.

No compiler, native execution, model calls, data targets, or deployment here.
"""

import hashlib
import itertools
import json
from pathlib import Path
import random

HERE = Path(__file__).parent
MAX64 = (1 << 64)-1
SCALE = 65535
ENTRY = 'ndu_terminal_gate'


def source():
    ops = []

    def emit(op, args, name, kind='u64', attrs=None):
        ops.append({'op':op, 'args':args, 'out':[{'name':name,'type':kind}],
                    'attrs':{} if attrs is None else attrs})
        return name

    for name, value in (('mask',65535),('s16',16),('s32',32),('s48',48),
                        ('zero',0),('one',1),('two',2),('four',4),('eight',8),('five',5)):
        emit('const',[],name,attrs={'value':value})
    for prefix, packed in (('q','qualities'),('f','floors')):
        emit('bit.and',[packed,'mask'],prefix+'0')
        for i, shift in enumerate(('s16','s32','s48'),1):
            shifted=emit('int.shr.checked',[packed,shift],prefix+'shift'+str(i))
            emit('bit.and',[shifted,'mask'],prefix+str(i))
    for i, flag in enumerate(('one','two','four','eight')):
        condition=emit('compare.lt',['q'+str(i),'f'+str(i)],'bad'+str(i),'bool')
        emit('select',[condition,flag,'zero'],'flag'+str(i))
    emit('compare.gt',['cost','budget'],'over_budget','bool')
    emit('select',['over_budget','s16','zero'],'cost_flag')
    emit('bit.or',['flag0','flag1'],'flags01')
    emit('bit.or',['flag2','flag3'],'flags23')
    emit('bit.or',['flags01','flags23'],'quality_flags')
    emit('bit.or',['quality_flags','cost_flag'],'failures')
    emit('compare.lt',['q0','q1'],'min01_condition','bool')
    emit('select',['min01_condition','q0','q1'],'min01')
    emit('compare.lt',['q2','q3'],'min23_condition','bool')
    emit('select',['min23_condition','q2','q3'],'min23')
    emit('compare.lt',['min01','min23'],'minimum_condition','bool')
    emit('select',['minimum_condition','min01','min23'],'minimum')
    emit('int.add.checked',['q0','q1'],'sum01')
    emit('int.add.checked',['q2','q3'],'sum23')
    emit('int.add.checked',['sum01','sum23'],'total')
    emit('int.shl.checked',['minimum','two'],'four_minimum')
    emit('int.add.checked',['total','four_minimum'],'utility_numerator')
    emit('int.shl.checked',['utility_numerator','five'],'score_bits')
    emit('bit.or',['score_bits','failures'],'result')
    params=[{'name':name,'type':'u64'} for name in ('qualities','floors','cost','budget')]
    assert len(ops) == 51
    return {'schema':'hepta.hia.program.v1','module':'ndu_terminal_gate_u16',
            'exports':[ENTRY], 'functions':[{'name':ENTRY,'params':params,'returns':['u64'],
            'effects':['trap'],'entry':'entry','blocks':[{'id':'entry','params':params,
            'ops':ops,'term':{'op':'ret','values':['result']}}]}]}


def pack(values):
    assert len(values)==4 and all(type(v) is int and 0<=v<=SCALE for v in values)
    return sum(v*65536**i for i,v in enumerate(values))


def reference(arguments):
    qualities,floors,cost,budget=arguments
    # Arithmetic division/remainder independently describes the lane format.
    q=[(qualities//65536**i)%65536 for i in range(4)]
    f=[(floors//65536**i)%65536 for i in range(4)]
    flags=sum((2**i if q[i]<f[i] else 0) for i in range(4))+(16 if cost>budget else 0)
    numerator=sum(q)+4*min(q)
    assert 0<=numerator<=8*SCALE and 0<=flags<32
    return 32*numerator+flags


def local_core(program,arguments):
    """Only the discovered scalar operations used by this fixture, not HIA admission."""
    function=program['functions'][0]
    assert all(type(x) is int and 0<=x<=MAX64 for x in arguments)
    values=dict(zip((p['name'] for p in function['params']),arguments))
    for ins in function['blocks'][0]['ops']:
        args=[values[name] for name in ins['args']]; op=ins['op']
        if op=='const': value=ins['attrs']['value']
        elif op=='bit.and': value=args[0]&args[1]
        elif op=='bit.or': value=args[0]|args[1]
        elif op=='compare.lt': value=args[0]<args[1]
        elif op=='compare.gt': value=args[0]>args[1]
        elif op=='select': value=args[1] if args[0] else args[2]
        elif op=='int.add.checked':
            value=args[0]+args[1]; assert 0<=value<=MAX64
        elif op=='int.shr.checked':
            assert 0<=args[1]<64; value=args[0]>>args[1]
        elif op=='int.shl.checked':
            assert 0<=args[1]<64; value=(args[0]<<args[1])&MAX64
        else: raise AssertionError(op)
        name=ins['out'][0]['name']; assert name not in values
        values[name]=value
    return values[function['blocks'][0]['term']['values'][0]]


def workload():
    cases=[]

    def add(q,f,cost,budget):
        arguments=[pack(q),pack(f),cost,budget]
        cases.append({'function':ENTRY,'arguments':arguments,
                      'expected':{'status':'returned','values':[reference(arguments)]}})

    for q in itertools.product((0,32768,65535),repeat=4):
        for cost,budget in ((0,0),(0,MAX64),(MAX64,0),(MAX64,MAX64)):
            add(q,(0,32768,32769,65535),cost,budget)
    for flags in range(32):
        add(tuple(32767 if flags&(1<<i) else 32768 for i in range(4)),
            (32768,)*4,1 if flags&16 else 0,0)
    floor=(1,2,4,8)
    for lane in range(4):
        for value in (floor[lane]-1,floor[lane],floor[lane]+1,65535):
            q=list(floor);q[lane]=value;add(q,floor,10,10)
    for cost,budget in ((0,0),(0,1),(1,0),(1,1),(MAX64-1,MAX64),
                        (MAX64,MAX64-1),(MAX64,MAX64),(MAX64-1,MAX64-1)):
        add((0,1,32768,65535),(0,1,32768,65535),cost,budget)
    rng=random.Random(20261219)
    for _ in range(132):
        add(tuple(rng.randrange(65536) for _ in range(4)),
            tuple(rng.randrange(65536) for _ in range(4)),rng.getrandbits(64),rng.getrandbits(64))
    assert len(cases)==512
    return {'schema':'hepta.hia.agent.workload.v1','cases':cases,
            'warmup_iterations':0,'repetitions':1}


def write(name,value):
    raw=(json.dumps(value,indent=2,sort_keys=True)+'\n').encode()
    path=HERE/name; assert not path.exists(),path
    path.write_bytes(raw)
    return {'path':name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    program,work=source(),workload()
    for case in work['cases']:
        assert local_core(program,case['arguments'])==case['expected']['values'][0]
    objective={'schema':'hepta.hia.agent.objective.v1','metric':'artifact_bytes',
               'required_claims':['core_admission','encoding_check'],
               'allow_unchanged':True,'min_improvement_ratio':0,'require_net_benefit':False}
    cost={'schema':'hepta.hia.agent.cost-policy.v1','expected_invocations':'0',
          'external_costs':{'model_tokens':None,'model_wall_ns':None,'discovery_wall_ns':None},
          'external_costs_complete':False}
    files=[write('source.core.json',program),write('workload.json',work),
           write('objective.json',objective),write('cost_policy.json',cost)]
    manifest={'schema':'ndu-terminal-gate-hia-plan-v1','catalog_sha256':
        '61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8',
        'scope':'New independent terminal utility and quality-floor/budget gate; no neural training or policy selection',
        'entry':ENTRY,'integer_parameters':['qualities:u64','floors:u64','cost:u64','budget:u64'],
        'integer_result':'u64: low bits0..3 are q_i<floor_i, bit4 is cost>budget; higher bits encode utility numerator',
        'lane_order':'text,image,audio,video occupy low-to-high unsigned 16-bit lanes',
        'quality_scale':65535,'utility':'(sum(q_i)+4*min(q_i))/(8*65535)',
        'quality_rounding':'Caller supplies floor(65535*quality); conservative floor cutoff is ceil(65535*required_quality)',
        'cost_units':'Caller chooses one common exact integer unit; experiment uses arbitrary synthetic u64 units',
        'maximum_result_exclusive':1<<24,'operations':51,'functions':1,'blocks':1,
        'source_schema':'hepta.hia.program.v1','native_target':'x86_64-unknown-linux-gnu; SysV scalar ABI',
        'workload_cases':512,'workload_groups':{'quality_grid_and_cost_extremes':324,
            'all_five_failure_bit_patterns':32,'lane_equal_adjacent_and_max':16,
            'cost_equal_adjacent_and_unsigned_max':8,'seeded_fixed_cases':132},
        'fixture_seed':20261219,'local_reference_agreements':512,
        'local_core_is_authoritative_hia_verifier':False,'all_input_native_proof_from_tests':False,
        'independent_native_refinement':'Known unsupported by the disclosed Safe Core operation list: this kernel uses shifts. Required claims stay admission and encoding; actual workload evidence is finite.',
        'float_or_matrix_or_exp_log_supported_by_this_kernel':False,
        'baseline_policy':'If permitted, compare the exact same emitted native artifact against the fixed expected values; unchanged allowed, no optimization/adoption claim.',
        'performance_or_deployment_winner_claimed':False,'old_unknown_job_reused_or_relaunched':False,
        'budget':{'max_candidates':1,'max_memory_bytes':'268435456','max_model_tokens':100000,
                  'max_native_wall_ms':60000,'max_total_wall_ms':300000},'files':files,
        'generator_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    identity=write('MANIFEST.json',manifest)
    print(json.dumps({'local_checks_passed':True,'cases':512,'operations':51,'manifest':identity,'files':files},sort_keys=True))


if __name__=='__main__': main()
