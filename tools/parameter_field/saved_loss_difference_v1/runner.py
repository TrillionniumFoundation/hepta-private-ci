"""Freeze and execute separately budgeted production and validation requests.

No original scale file is written and no step is re-run. Failed requests remain.
"""
import argparse
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import resource
import shutil
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
CORE=Path('/workspace/scratch/80a60dcb04f5/implementation/tools/parameter_field/hierarchical_probability_v1')
SCALE=CORE/'scale'
PACKAGE_FILES=('__init__.py','meter.py','bounded_log.py','loss.py','runner.py')
CORE_FILES=('__init__.py','arithmetic.py','model.py','statistics.py','saving.py')

def now(): return datetime.now(timezone.utc).isoformat()
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def record(path): return {'bytes':path.stat().st_size,'sha256':digest(path)}
def write(path,value):
    path.write_text(json.dumps(value,sort_keys=True,indent=2,default=str)+'\n')
    return {'path':path.name,**record(path)}

def prepare(request,kind,producer='core_quantize',production=None):
    if request.exists(): raise RuntimeError('refusing to overwrite a frozen request')
    request.mkdir(parents=True)
    (request/'inputs').mkdir()
    if kind=='production':
        pairs={'tree_input.json':SCALE/'tree_input.json','model_input.json':SCALE/'model_input.json',
               'samples_input.json':SCALE/'samples_input.json','original_candidate.json':SCALE/'run_0001/candidate.json',
               'original_scale_result.json':SCALE/'run_0001/result.json','original_scale_profile.json':SCALE/'scale_profile.json',
               'original_frozen_manifest.json':SCALE/'frozen_manifest.json'}
        proposal=json.loads(pairs['original_candidate.json'].read_text())
        expected={'parent':proposal['parent'],'proposal':proposal['candidate'],'tree':proposal['tree']}
    else:
        if production is None: raise RuntimeError('production request is required')
        result=json.loads((production/'result.json').read_text())
        if result['status']!='production_saved_not_yet_verified': raise RuntimeError('production did not finish saving')
        pairs={name:production/name for name in ('parent.json','parent.f64','candidate.json','candidate.f64')}
        pairs.update({'samples_input.json':production/'inputs/samples_input.json',
                      'production_result.json':production/'result.json','production_protocol.json':production/'protocol.json',
                      'original_candidate.json':production/'inputs/original_candidate.json'})
        expected={'parent':result['parent_identity'],'saved_candidate':result['saved_candidate_identity'],
                  'dataset':result['dataset_identity'],'tree':result['tree_identity']}
    inputs,origins,sources={},{},{}
    for name,origin in pairs.items():
        shutil.copyfile(origin,request/'inputs'/name)
        inputs[name]=record(request/'inputs'/name)
        origins[name]={'path':str(origin),**record(origin)}
    extras=('quantize_sparse.py',) if (HERE/'quantize_sparse.py').exists() else ()
    for family,folder,names in (('package',HERE,PACKAGE_FILES+extras),('core',CORE,CORE_FILES)):
        destination=request/'execution_source'/family
        destination.mkdir(parents=True)
        for name in names:
            shutil.copyfile(folder/name,destination/name)
            sources[family+'/'+name]={'original':str(folder/name),**record(folder/name)}
    protocol={'schema':'hepta.saved-loss-difference.frozen-request.v1','prepared_utc':now(),
              'request_kind':kind,'request_id':request.name,'production_budget_operations_before_freeze':0,
              'operation_limit':2000000,'one_budget_for_entire_request':True,'budget_reset_on_refusal':False,
              'counter_scope':'Original core Budget.op plus metered integer divmod/shift/bit_length; one inherited counter and unchanged maximum. Core host loops, parse, hash and IO retain separate wall accounting.',
              'distinct_from_original_scale_request':True,
              'original_scale_result_sha256':digest(SCALE/'run_0001/result.json'),
              'original_candidate_sha256':digest(SCALE/'run_0001/candidate.json'),
              'producer':producer if kind=='production' else None,'production_request':str(production) if production else None,
              'retention':'1/2','saved_node_precision':53,'log_precision':96,'log_series_terms':32,
              'maximum_binary_exponent':24,'expected':expected,
              'scale_shape':{'tokens':50000,'nodes':51613,'internal':1613,'components':2,'depth':4,'rows':256,'floor':'1/64','gate_bits':8},
              'not_performed':['step','training','data_change','parameter_search','original_eta_acceptance','global_epsilon_optimality'],
              'failure_policy':'Preserve refusal and all prior artifacts. No limit increase or data reduction.',
              'inputs':inputs,'original_input_locations':origins,'sources':sources}
    write(request/'protocol.json',protocol)
    (request/'protocol.sha256').write_text(digest(request/'protocol.json')+'\n')
    print(json.dumps({'status':'prepared','kind':kind,'request':str(request),'protocol_sha256':digest(request/'protocol.json')},indent=2))

def check_frozen(request,protocol):
    if digest(request/'protocol.json')!=(request/'protocol.sha256').read_text().strip():
        raise RuntimeError('protocol changed')
    for name,expected in protocol['inputs'].items():
        if record(request/'inputs'/name)!=expected: raise RuntimeError('input changed: '+name)
    for name,expected in protocol['sources'].items():
        wanted={key:expected[key] for key in ('bytes','sha256')}
        if record(request/'execution_source'/name)!=wanted or record(Path(expected['original']))!=wanted:
            raise RuntimeError('source changed: '+name)
    for name,expected in protocol['original_input_locations'].items():
        if record(Path(expected['path']))!={key:expected[key] for key in ('bytes','sha256')}:
            raise RuntimeError('original input changed: '+name)

def execute(request):
    if (request/'result.json').exists(): raise RuntimeError('refusing to re-execute existing request')
    protocol=json.loads((request/'protocol.json').read_text())
    check_frozen(request,protocol)
    wall_started,cpu_started=time.perf_counter(),time.process_time()
    from .meter import MeteredBudget
    from tools.parameter_field.hierarchical_probability_v1.arithmetic import Refusal,require
    from tools.parameter_field.hierarchical_probability_v1.model import Tree,Model
    from tools.parameter_field.hierarchical_probability_v1.statistics import Dataset
    from tools.parameter_field.hierarchical_probability_v1.saving import quantize,encode,decode
    from .loss import verify_difference
    budget=MeteredBudget(protocol['operation_limit'])
    report={'schema':'hepta.saved-loss-difference.request-result.v1','request_kind':protocol['request_kind'],
            'request_id':request.name,'protocol_sha256':digest(request/'protocol.json'),'started_utc':now(),
            'status':'running','stages':[],'artifacts':[],'budget_resets':0,
            'environment':{'python':sys.version,'platform':platform.platform(),'execution':'single-process CPU; no accelerator',
                           'core_import_path':str(CORE),'package_import_path':str(HERE)},
            'original_scale_request_not_modified':True,
            'scope':'Actual saved-model loss change only; original eta gate and global epsilon optimality not evaluated.'}

    def checkpoint():
        report['budget']=budget.receipt()
        write(request/'checkpoint.json',report)

    def stage(name,action):
        entry={'name':name,'operations_before':budget.operations}
        wall,cpu=time.perf_counter(),time.process_time()
        try:
            result=action()
            entry['status']='completed'
            return result
        except Exception as error:
            entry.update(status='refused' if isinstance(error,Refusal) else 'failed',error=str(error))
            raise
        finally:
            entry.update(operations_after=budget.operations,arithmetic_operations=budget.operations-entry['operations_before'],
                         wall_seconds=time.perf_counter()-wall,cpu_seconds=time.process_time()-cpu)
            report['stages'].append(entry)
            checkpoint()

    def read(name): return json.loads((request/'inputs'/name).read_text())

    def shape(model):
        spec=protocol['scale_shape']
        require(len(model.tree.leaves)==spec['tokens'] and len(model.tree.children)==spec['nodes']
                and len(model.tree.internal)==spec['internal'] and model.tree.depth==spec['depth']
                and len(model.rows)==spec['components'],'frozen model shape')
        require(all(model.tree.deltas[n]==Fraction(spec['floor']) for n in model.tree.internal),'frozen floors')

    def dataset(parent):
        rows=read('samples_input.json')['rows']
        require(len(rows)==protocol['scale_shape']['rows'],'frozen sample count')
        parsed=[]
        for gates,token,weight in rows:
            gates=tuple(Fraction(v) for v in gates)
            require(all(v.denominator<=256 and v.denominator&(v.denominator-1)==0 for v in gates),'frozen Q8 gates')
            require(type(weight) is int and 1<=weight<=9,'frozen integer weights')
            parsed.append((gates,token,weight))
        return Dataset.build(parent,parsed,budget)

    def save_model(model,stem):
        manifest,payload=encode(model,53,budget)
        (request/(stem+'.json')).write_bytes(manifest)
        (request/(stem+'.f64')).write_bytes(payload)
        for suffix in ('json','f64'):
            path=request/(stem+'.'+suffix)
            report['artifacts'].append({'path':path.name,**record(path)})
        return model.identity

    try:
        if protocol['request_kind']=='production':
            def admit():
                tree_input=read('tree_input.json')
                floors=[Fraction(v) if v is not None else None for v in tree_input['deltas']]
                tree=Tree.build(tree_input['children'],floors,tree_input['tokens'],budget)
                parent=Model.build(tree,[[[Fraction(v) for v in row] for row in block]
                                         for block in read('model_input.json')['rows']],budget)
                original=read('original_candidate.json')
                proposal=Model.build(tree,[[[Fraction(v) for v in row] for row in block]
                                           for block in original['rows']],budget)
                require(parent.identity==protocol['expected']['parent']==original['parent'],'original parent identity')
                require(proposal.identity==protocol['expected']['proposal']==original['candidate'],'original proposal identity')
                require(tree.identity==protocol['expected']['tree']==original['tree'],'original tree identity')
                shape(parent)
                return parent,proposal
            parent,proposal=stage('admit_original_tree_parent_and_candidate',admit)
            data=stage('admit_complete_frozen_dataset',lambda:dataset(parent))
            report.update(parent_identity=parent.identity,exact_proposal_identity=proposal.identity,
                          dataset_identity=data.identity,tree_identity=parent.tree.identity)
            if protocol['producer']=='core_quantize':
                action=lambda:quantize(parent,proposal,Fraction(1,2),53,budget)
            elif protocol['producer']=='reuse_unchanged_rows':
                from .quantize_sparse import quantize_reuse_unchanged
                action=lambda:quantize_reuse_unchanged(parent,proposal,Fraction(1,2),53,budget)
            else: raise RuntimeError('unknown frozen producer')
            candidate=stage('quantize_original_candidate_once',action)
            report['saved_candidate_identity']=candidate.identity
            stage('encode_parent_actual_bytes',lambda:save_model(parent,'parent'))
            stage('encode_candidate_actual_bytes',lambda:save_model(candidate,'candidate'))
            report['status']='production_saved_not_yet_verified'
            report['saved_byte_loss_certificate']='not_evaluated_in_production_request'
        elif protocol['request_kind']=='verification':
            def restore(stem):
                restored=decode((request/'inputs'/(stem+'.json')).read_bytes(),
                                (request/'inputs'/(stem+'.f64')).read_bytes(),budget)
                shape(restored)
                return restored
            parent=stage('decode_actual_parent_bytes',lambda:restore('parent'))
            candidate=stage('decode_actual_candidate_bytes',lambda:restore('candidate'))
            require(parent.identity==protocol['expected']['parent'],'decoded parent identity')
            require(candidate.identity==protocol['expected']['saved_candidate'],'decoded candidate identity')
            data=stage('admit_complete_frozen_dataset',lambda:dataset(parent))
            require(data.identity==protocol['expected']['dataset'],'frozen dataset identity')
            certificate=stage('strict_full_data_loss_difference',lambda:verify_difference(
                parent,candidate,data,retention=Fraction(1,2),precision=96,terms=32,
                maximum_exponent=24,expected_parent=protocol['expected']['parent'],budget=budget))
            report['artifacts'].append(write(request/'loss_certificate.json',certificate))
            report.update(parent_identity=parent.identity,saved_candidate_identity=candidate.identity,
                          dataset_identity=data.identity,tree_identity=parent.tree.identity,
                          status=certificate['status'],raw_lower=certificate['raw_lower'],raw_upper=certificate['raw_upper'],
                          mean_lower=certificate.get('mean_lower'),mean_upper=certificate.get('mean_upper'),
                          original_eta_acceptance='not_evaluated',global_epsilon_optimality='not_evaluated')
            if certificate.get('mean_lower') is not None:
                with localcontext() as context:
                    context.prec=70
                    for name in ('mean_lower','mean_upper'):
                        value=certificate[name]
                        report['display_only_'+name]=str(Decimal(value.numerator)/Decimal(value.denominator))
        else: raise RuntimeError('unknown request kind')
    except Exception as error:
        report['status']='budget_or_validity_refusal' if isinstance(error,Refusal) else 'unexpected_failure'
        report['failure']={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
    try:
        check_frozen(request,protocol)
        report['frozen_sources_inputs_and_originals_unchanged']=True
    except Exception as error:
        report.update(status='identity_failure',frozen_sources_inputs_and_originals_unchanged=False,identity_failure=str(error))
    report.update(finished_utc=now(),budget=budget.receipt(),
                  wall_seconds_after_initial_freeze_check=time.perf_counter()-wall_started,
                  cpu_seconds_after_initial_freeze_check=time.process_time()-cpu_started,
                  peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024))
    write(request/'result.json',report)
    (request/'result.sha256').write_text(digest(request/'result.json')+'\n')
    print(json.dumps({key:report[key] for key in ('request_kind','request_id','status','budget','wall_seconds_after_initial_freeze_check')},indent=2))
    if 'display_only_mean_lower' in report:
        print(json.dumps({key:report[key] for key in ('display_only_mean_lower','display_only_mean_upper')},indent=2))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('prepare-production','prepare-verification','execute'))
    parser.add_argument('--request',type=Path,required=True)
    parser.add_argument('--producer',choices=('core_quantize','reuse_unchanged_rows'),default='core_quantize')
    parser.add_argument('--production',type=Path)
    args=parser.parse_args()
    if args.action=='prepare-production': prepare(args.request,'production',args.producer)
    elif args.action=='prepare-verification': prepare(args.request,'verification',production=args.production)
    else: execute(args.request)

if __name__=='__main__': main()
