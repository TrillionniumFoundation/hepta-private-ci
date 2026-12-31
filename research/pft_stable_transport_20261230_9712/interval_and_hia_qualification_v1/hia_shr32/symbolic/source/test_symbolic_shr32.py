"""Prepared symbolic unit qualification; never loads an HIA ELF or producer.

Exact AST-selected Core model and complete x64 module are under test. This is
not a whole-checker import, canonical admission, ELF binding or HIA proof receipt.
"""
import ast
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import types
import unittest

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
EXPECTED={'core_source.py':'04721073e033eb47e4f40b8b0ad7ab7de7e9493053b43008028eadbdfe2e42eb',
          'machine_source.py':'8566837f0221779b6ccede9d04c85fe7e6cf193818923d8783080ec679bb35d4'}
EXPECTED_SOLVER={'name':'Z3','version':'4.15.4',
    'binding_sha256':'47a3218e5e032a0d5b3ea0fdd581a721d1cb64f2ab7b7320549a8e2f41c86f61',
    'library_sha256':'56d9977b9276bcb8cda9973a14058fcaa9f3bfee14ed57408b9faacd76d4d8f3'}
LOG=[]
COUNTS={'core_model_attempted':0,'core_model_completed':0,'core_model_rejected':0,
        'machine_model_attempted':0,'machine_model_completed':0,'machine_model_rejected':0,
        'numeric_boundary_checks':0,'mutant_models':0}
BOUNDARIES=[0,1,(1<<31)-1,1<<31,(1<<32)-1,1<<32,1<<63,(1<<64)-1]
Z=CORE=MACHINE=OUTPUT=None


def sources():
    result={}
    for name,expected in EXPECTED.items():
        path=ROOT/name
        if path.is_symlink() or not path.is_file():raise ValueError('regular frozen source required')
        data=path.read_bytes();digest=sha256(data).hexdigest()
        if digest!=expected:raise ValueError('source identity mismatch: '+name)
        result[name]={'sha256':digest,'bytes':len(data)}
    return result


def core_model():
    path=ROOT/'core_source.py';tree=ast.parse(path.read_text(),filename=str(path))
    names={'WIDTHS','WIDTHS_V2','LOANS','WORD_MEMORY','PINNED_Z3_VERSION',
           'SafeCoreRejected','require','_Theory','_solver_identity'}
    keep=[]
    for node in tree.body:
        if isinstance(node,ast.Assign):
            if {t.id for t in node.targets if isinstance(t,ast.Name)} & names:keep.append(node)
        elif isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in names:keep.append(node)
    namespace={'time':time,'Path':Path,'sha256':sha256}
    exec(compile(ast.Module(body=keep,type_ignores=[]),str(path),'exec'),namespace)
    if not names<=namespace.keys():raise ValueError('Core AST inventory incomplete')
    return namespace


class Mutation(ast.NodeTransformer):
    def __init__(self,kind):self.kind=kind;self.changed=0
    def visit_Call(self,node):
        node=self.generic_visit(node)
        if (self.kind=='arithmetic' and isinstance(node.func,ast.Attribute) and
            isinstance(node.func.value,ast.Name) and node.func.value.id=='z' and
            node.func.attr=='LShR' and [ast.dump(x) for x in node.args]==
            [ast.dump(ast.Name(id='old',ctx=ast.Load())),ast.dump(ast.Name(id='count',ctx=ast.Load()))]):
            self.changed+=1
            return ast.copy_location(ast.BinOp(left=node.args[0],op=ast.RShift(),right=node.args[1]),node)
        return node
    def visit_Assign(self,node):
        node=self.generic_visit(node)
        if (self.kind=='stale_flags' and len(node.targets)==1 and
            ast.dump(node.targets[0])==ast.dump(ast.Attribute(value=ast.Name(id='state',ctx=ast.Load()),attr='flags',ctx=ast.Store())) and
            any(isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute) and x.func.attr=='Extract' for x in ast.walk(node.value))):
            self.changed+=1;return ast.copy_location(ast.Pass(),node)
        return node


def machine_model(mutation=None):
    path=ROOT/'machine_source.py';tree=ast.parse(path.read_text(),filename=str(path))
    if mutation is not None:
        change=Mutation(mutation);tree=change.visit(tree);ast.fix_missing_locations(tree)
        if change.changed!=1:raise ValueError('mutation did not target exactly one expression')
        COUNTS['mutant_models']+=1
    name='isolated_symbolic_machine_'+str(mutation);module=types.ModuleType(name)
    module.__file__=str(path);sys.modules[name]=module
    exec(compile(tree,str(path),'exec'),module.__dict__)
    return module


def progress(entry):
    record={'query':entry,'counts':COUNTS}
    with (OUTPUT/'QUERY_TRACE.jsonl').open('a') as f:
        f.write(json.dumps(record,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())


def query(name,theory,violation,expected,observed=None):
    if len(LOG)>=32:raise ValueError('fixed query budget exceeded')
    solver=Z.Solver(ctx=theory.ctx);solver.set(timeout=1000);solver.add(violation)
    entry={'index':len(LOG),'name':name,'expected':expected,'status':'attempted','timeout_ms':1000}
    LOG.append(entry)
    data=solver.to_smt2().encode();path=OUTPUT/('query_'+str(entry['index']).zfill(2)+'.smt2')
    with path.open('xb') as f:f.write(data)
    entry.update(query_sha256=sha256(data).hexdigest(),query_bytes=len(data))
    progress(entry)
    started=time.perf_counter()
    try:
        result=solver.check();entry.update(result=str(result),status='completed')
        if result==Z.unknown:entry['reason_unknown']=solver.reason_unknown()
        if result==Z.sat and observed:
            entry['counterexample']={k:str(solver.model().eval(v,model_completion=True)) for k,v in observed.items()}
        if str(result)!=expected:raise AssertionError('unexpected solver result for '+name)
    except BaseException as exc:
        entry['error']={'type':type(exc).__name__,'message':str(exc)};raise
    finally:
        entry['wall_seconds']=time.perf_counter()-started;progress(entry)


def core_case(count=32,value_type='u64'):
    t=CORE['_Theory'](Z,6000,widths=CORE['WIDTHS_V2'])
    param={'name':'x','type':value_type}
    block={'id':'entry','params':[param],'ops':[
        {'op':'const','args':[],'out':[{'name':'n','type':'u64'}],'attrs':{'value':count}},
        {'op':'int.shr.checked','args':['x','n'],'out':[{'name':'q','type':'u64'}],'attrs':{}}],
        'term':{'op':'ret','values':['q']}}
    fn={'params':[param],'entry':'entry','returns':['u64']}
    t.arguments(fn);COUNTS['core_model_attempted']+=1
    try:out=t.reference(fn,{'entry':block},None)
    except CORE['SafeCoreRejected']:
        COUNTS['core_model_rejected']+=1;raise
    COUNTS['core_model_completed']+=1
    if len(out)!=1 or out[0]['kind']!='return':raise AssertionError('Core terminal shape')
    return t,out[0]['value'],out[0]['path'],t.words[0]


def bytes_program(count,observation,masked=False,symbolic=False):
    data=bytes.fromhex('4889f8')  # MOV RAX,RDI, supplied independently of producer.
    if masked or symbolic:
        data+=bytes.fromhex('4889f1')  # MOV RCX,RSI.
        if masked:data+=bytes.fromhex('4883e1c04883c920')  # AND -64; OR 32.
    else:data+=bytes.fromhex('48b9')+count.to_bytes(8,'little')
    data+=bytes.fromhex('48d3e8')
    if observation in ('cf','zf'):
        data+=bytes.fromhex('400f92c0' if observation=='cf' else '400f94c0')
        data+=bytes.fromhex('48b9ff000000000000004821c8')  # Preserve low output byte only.
    return data+b'\xc3'


def machine_case(count=32,observation='value',masked=False,symbolic=False,module=None):
    module=MACHINE if module is None else module
    t=CORE['_Theory'](Z,6000,widths=CORE['WIDTHS_V2'])
    x=Z.BitVec('input_x',64,ctx=t.ctx);k=Z.BitVec('input_count_high_bits',64,ctx=t.ctx)
    code=bytes_program(count,observation,masked,symbolic)
    COUNTS['machine_model_attempted']+=1
    try:
        machine=module.Executor(t,{'text':code,'entry':0,'calls':{}},[x,k],None,
            acyclic_scalar_calls=True,constant_u64_shr32_forms=True)
        out=machine.run()
    except module.SafeCoreMachineRejected:
        COUNTS['machine_model_rejected']+=1;raise
    COUNTS['machine_model_completed']+=1
    if len(out)!=1 or out[0]['kind']!='return':raise AssertionError('machine terminal shape')
    return t,machine,out[0],x,k,code


def oracle(theory,x,observation):
    high=Z.Extract(63,32,x)
    if observation=='value':return Z.Concat(Z.BitVecVal(0,32,ctx=theory.ctx),high)
    flag=(Z.Extract(31,31,x)==1) if observation=='cf' else high==0
    return Z.If(flag,theory.bv(1),theory.bv(0))


class Controls(unittest.TestCase):
    def check_boundaries(self,t,actual,x,observation,k=None):
        for value in BOUNDARIES:
            replacements=[(x,t.bv(value))]
            if k is not None:replacements.append((k,t.bv(0xfedcba9876543210)))
            got=Z.simplify(Z.substitute(actual,*replacements))
            expected=value//(1<<32) if observation=='value' else (value//(1<<31))%2 if observation=='cf' else int(value//(1<<32)==0)
            self.assertTrue(Z.is_bv_value(got));self.assertEqual(got.as_long(),expected)
            COUNTS['numeric_boundary_checks']+=1

    def test_core_all_unsigned64_values(self):
        t,value,path,x=core_case()
        query('core_unsigned_quotient',t,Z.Or(value!=oracle(t,x,'value'),Z.Not(path)),'unsat')
        self.check_boundaries(t,value,x,'value')

    def test_core_wrong_count_and_width_rejected(self):
        for count,typ in [(31,'u64'),(33,'u64'),(32,'u32')]:
            with self.subTest(count=count,type=typ),self.assertRaises(CORE['SafeCoreRejected']):core_case(count,typ)

    def test_machine_values_flags_and_masked_counts(self):
        for count,masked in [(32,False),(96,False),(160,False),(32,True)]:
            for observation in ['value','cf','zf']:
                t,m,out,x,k,code=machine_case(count,observation,masked)
                bad=Z.Or(out['value']!=oracle(t,x,observation),Z.Not(out['path']),
                    *m.faults,*m.abi_faults)
                query('machine_'+str(count)+'_'+str(masked)+'_'+observation,t,bad,'unsat')
                LOG[-1].update(machine_bytes_hex=code.hex(),decoded_instructions=len(m.code),machine_steps=m.steps)
                self.check_boundaries(t,out['value'],x,observation,k)

    def test_reachable_wrong_or_unknown_machine_count_rejected(self):
        for count in [0,1,31,33,63,64,(1<<64)-1]:
            with self.subTest(count=count),self.assertRaises(MACHINE.SafeCoreMachineRejected):machine_case(count)
        with self.assertRaises(MACHINE.SafeCoreMachineRejected):machine_case(symbolic=True)

    def test_arithmetic_shift_mutant_has_counterexample(self):
        mutant=machine_model('arithmetic');t,m,out,x,k,_=machine_case(module=mutant)
        query('mutant_arithmetic_instead_of_logical',t,out['value']!=oracle(t,x,'value'),'sat',
            {'x':x,'mutant':out['value'],'expected':oracle(t,x,'value')})

    def test_stale_flags_mutant_has_counterexamples(self):
        mutant=machine_model('stale_flags')
        for observation in ['cf','zf']:
            t,m,out,x,k,_=machine_case(observation=observation,module=mutant)
            query('mutant_stale_'+observation,t,out['value']!=oracle(t,x,observation),'sat',
                {'x':x,'mutant':out['value'],'expected':oracle(t,x,observation)})


def main():
    global Z,CORE,MACHINE,OUTPUT
    if len(sys.argv)!=2:raise ValueError('one fresh operator-created output directory required')
    OUTPUT=Path(sys.argv[1]);result={'schema':'pft971240.hia-shr32-symbolic-units.v1','status':'started',
        'scope':'AST-selected exact Core model and complete machine module, independent raw-byte units',
        'whole_checker_imported':False,'whole_program_admission':False,'elf_binder_used':False,
        'hia_native_images_loaded':0,'hia_native_images_executed':0,'hia_service_requests':0,
        'native_proof_receipt_issued':False,'counts':COUNTS,'queries':LOG,
        'observed_process':{'sys_executable':sys.executable,'python':sys.version,
            'cpu_affinity':sorted(os.sched_getaffinity(0)),
            'address_space_limit':list(resource.getrlimit(resource.RLIMIT_AS)),
            'cpu_seconds_limit':list(resource.getrlimit(resource.RLIMIT_CPU))}}
    start=time.perf_counter();before=None
    try:
        before=sources();import z3 as Z
        CORE=core_model();result['solver_identity']=CORE['_solver_identity'](Z)
        if result['solver_identity']!=EXPECTED_SOLVER:raise ValueError('original proof solver identity mismatch')
        MACHINE=machine_model();stream=io.StringIO()
        run=unittest.TextTestRunner(stream=stream,verbosity=2,failfast=True).run(unittest.defaultTestLoader.loadTestsFromTestCase(Controls))
        result.update(methods_run=run.testsRun,failures=len(run.failures),errors=len(run.errors),stdout=stream.getvalue())
        if not run.wasSuccessful():raise AssertionError('symbolic unit failures')
        if len(LOG)!=16 or sum(q['result']=='unsat' for q in LOG)!=13 or sum(q['result']=='sat' for q in LOG)!=3:
            raise AssertionError('exact query inventory mismatch')
        result['status']='symbolic_units_passed_full_artifact_chain_pending'
    except BaseException as exc:
        result['status']='failed';result['error']={'type':type(exc).__name__,'message':str(exc)}
    finally:
        result['wall_seconds']=time.perf_counter()-start;result['source_before']=before
        try:result['source_after']=sources();result['source_unchanged']=before==result['source_after']
        except BaseException as exc:result['source_unchanged']=False;result['source_error']=str(exc)
        if not result['source_unchanged']:result['status']='failed'
        with (OUTPUT/'SYMBOLIC_UNIT_RESULTS_V1.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps({k:result[k] for k in ['status','counts','source_unchanged']}))
    return 0 if result['status']=='symbolic_units_passed_full_artifact_chain_pending' else 1


if __name__=='__main__':sys.exit(main())
