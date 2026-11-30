"""One fixed enlarged-radius certificate from existing authenticated records."""
import time
START_CPU, START_WALL = time.process_time(), time.monotonic()
import ast
from fractions import Fraction
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import signal
import struct
import sys
import traceback
import zipfile

CAP = 2 << 20


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def checked(path, expected):
    if Path(path).is_symlink():raise ValueError('regular immutable input')
    with Path(path).open('rb') as stream:raw=stream.read(CAP+1)
    if len(raw)>CAP or pin(raw)!=expected:raise ValueError('complete byte identity')
    budget()
    return raw


def write(path, value):
    raw=json.dumps(value,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n'
    if len(raw)>1<<20:raise ValueError('bounded output')
    with Path(path).open('xb') as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return pin(raw)


def budget():
    if time.process_time()-START_CPU>10 or time.monotonic()-START_WALL>15:
        raise TimeoutError('fixed arithmetic body budget')


def alarm(_sig,_frame):
    raise TimeoutError('fixed arithmetic wall alarm')


def fraction(value):
    if set(value)!={'numerator','denominator'}:raise ValueError('fraction schema')
    answer=Fraction(int(value['numerator']),int(value['denominator']))
    if max(answer.numerator.bit_length(),answer.denominator.bit_length())>8192:
        raise ValueError('bounded exact fraction')
    return answer


def array(raw, shape, expected_sha):
    if raw[:8]!=b'\x93NUMPY\x01\x00':raise ValueError('original NPY version')
    length=int.from_bytes(raw[8:10],'little')
    if length>1024:raise ValueError('bounded original header')
    header=ast.literal_eval(raw[10:10+length].decode('latin1'))
    data=raw[10+length:]
    if (header!={'descr':'<f8','fortran_order':False,'shape':shape}
            or len(data)!=8*math.prod(shape) or hashlib.sha256(data).hexdigest()!=expected_sha):
        raise ValueError('complete original array words')
    return data


def main():
    protocol_path, protocol_sha, inputs_path, output_path=sys.argv[1:]
    out=Path(output_path);out.mkdir(mode=0o700,parents=False,exist_ok=False)
    state={'schema':'hepta.fit53.expanded114.actual.v1','status':'FAILED',
           'stage':'SOURCE','error':None,'component':None,'protocol_sha256':protocol_sha,
           'work':{'model_forwards':0,'graph_DPs':0,'minimum_hit_DPs':0,
                   'numerical_optimizers':0,'new_candidates':0,'new_dual_vectors':0,
                   'new_radius_factors_evaluated':0}}
    signal.signal(signal.SIGALRM,alarm);signal.setitimer(signal.ITIMER_REAL,15)
    try:
        root=Path(protocol_path).resolve().parent
        raw=Path(protocol_path).read_bytes()
        if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=protocol_sha:
            raise ValueError('frozen protocol bytes')
        p=json.loads(raw)
        if p['status']!='FROZEN_FOR_ONE_LOCAL_STUDY' or p['radius_factor']!={'numerator':'57','denominator':'50'}:
            raise ValueError('single frozen factor')
        if not sys.dont_write_bytecode:raise ValueError('no bytecode writes')
        for name,expected in p['source_files'].items():checked(root/name,expected)
        write(out/'SOURCE_AUTH.json',{'all_sources_matched':True,'source_files':p['source_files']})
        if 'radius_certificate' in sys.modules:raise ValueError('fresh component import')
        spec=importlib.util.spec_from_file_location('radius_certificate',root/'radius_certificate.py')
        component=importlib.util.module_from_spec(spec)
        sys.modules['radius_certificate']=component;spec.loader.exec_module(component)
        state['stage']='ORIGINAL_BYTES'
        raw=Path(inputs_path).read_bytes()
        if len(raw)>65536:raise ValueError('bounded private input locations')
        paths=json.loads(raw)
        if set(paths)!=set(p['input_files']):raise ValueError('exact original input set')
        blobs={name:checked(paths[name],expected) for name,expected in p['input_files'].items()}
        old=json.loads(blobs['filtration'])
        necessary=json.loads(blobs['necessary_summary'])['parents']['53']
        if any(old[k] is not True for k in ('owned_source_closure_authenticated',
                'original_owned_source_and_necessity_receipts_authenticated',
                'numerical_capsule_authenticated','original_first_unscaled_dual_reverified')):
            raise ValueError('old authenticated whole-certificate chain')
        if (necessary['status']!='JOINT_ALL_GRAPH_UPPER_EXCLUDED'
                or necessary['retained_constraint_count']!=48
                or necessary['discarded_constraint_indices']!=[]
                or necessary['classification']['necessary_nodes']!=45
                or necessary['classification']['optimal_tie_nodes']!=0
                or necessary['classification']['unique_but_avoidable_nodes']!=0
                or necessary['filtered']!=necessary['original']
                or necessary['original_complete_multiplier_sha256']!=p['old_multiplier_sha256']
                or necessary['retained_multiplier_sha256']!=p['old_multiplier_sha256']):
            raise ValueError('original necessary support differs')
        ray=old['original_fixed_ray']['ray']
        if (old['original_fixed_ray']['retained_rows']!=p['original_positive_rows']
                or old['original_fixed_ray']['reused_necessity_result']!=p['original_necessity_fit']
                or ray['input_word_sha256']['multiplier_sha256']!=p['old_multiplier_sha256']
                or ray['input_word_sha256']['matrix_sha256']!=p['arrays']['matrix']['sha256']
                or ray['input_word_sha256']['rhs_sha256']!=p['arrays']['outer']['sha256']
                or ray['input_word_sha256']['parent_q_sha256']!=p['arrays']['parent_q']['sha256']):
            raise ValueError('same old dual and complete affine words')
        lower=fraction(ray['fixed_lower_bound']);r2=fraction(ray['original_radius_squared'])
        if (lower!=fraction(ray['alpha'])-fraction(ray['beta'])/2
                or lower!=fraction(necessary['original']['lower_bound'])
                or r2/2!=fraction(necessary['original']['original_ball_objective_bound'])
                or 2*lower<=r2):raise ValueError('original exact dual identity')
        with zipfile.ZipFile(io.BytesIO(blobs['system'])) as z:
            names=z.namelist()
            if len(names)!=4 or set(names)!={n+'.npy' for n in p['arrays']}:
                raise ValueError('complete original four-array container')
            raw_arrays={}
            for name,expected in p['arrays'].items():
                info=z.getinfo(name+'.npy')
                if info.file_size>CAP:raise ValueError('bounded array entry')
                raw_arrays[name]=array(z.read(info),tuple(expected['shape']),expected['sha256'])
        words=struct.unpack('<147d',raw_arrays['parent_q'])
        write(out/'INPUT_BINDINGS.json',{'original_files':p['input_files'],
            'array_word_pins':p['arrays'],'same_old_positive_rows':p['original_positive_rows'],
            'same_original_multiplier_sha256':p['old_multiplier_sha256'],
            'old_necessity_result':p['original_necessity_fit'],
            'old_lambda_array_not_loaded_or_reoptimized':True})
        state['stage']='FIXED_FACTOR_PROOF'
        state['work']['new_radius_factors_evaluated']=1
        certificate=component.certify(words,lower,r2,budget)
        write(out/'COMPONENT.json',certificate)
        state['component']=certificate
        state['source_closure_authenticated']=True
        state['original_owned_certificate_chain_authenticated_by_pinned_bytes']=True
        state['same_old_rhs_words_authenticated']=True
        state['new_source_domain_containment_certified']=certificate['original_outer_rhs_valid_without_changing_words']
        state['new_numeric_capsule_qualified']=False
        state['original_numeric_premises_required']=True
        state['actual_head_created_or_validated']=False
        state['production_adoption']=False
        state['outer_rhs_recomputed']=False
        state['outer_rhs_inherited_with_new_validity_proof']=certificate['original_outer_rhs_valid_without_changing_words']
        state['runtime_versions']={'python':sys.version.split()[0],
            'numpy_imported':any(n=='numpy' or n.startswith('numpy.') for n in sys.modules)}
        if state['runtime_versions']['numpy_imported']:raise ValueError('unexpected numerical library')
        budget();state['status']='COMPLETE';state['stage']='COMPLETE'
    except BaseException:
        state['error']=traceback.format_exc()
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
    state['body_cost_excludes_final_write']={'cpu_seconds':time.process_time()-START_CPU,
        'wall_seconds':time.monotonic()-START_WALL,'initial_time_import_excluded':True}
    write(out/'RESULT.json',state)
    return 0 if state['status']=='COMPLETE' else 1


if __name__=='__main__':raise SystemExit(main())
