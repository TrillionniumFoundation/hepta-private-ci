"""Non-SMT source-scope/decoder controls; not admission or native refinement.

Core fragments are AST-selected from exact frozen source to avoid importing the
producer/admission dependency closure. The real x64 decoder module is loaded.
No ELF is built or loaded. A passing result does not qualify symbolic semantics.
"""
import ast
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import unittest

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
COUNTS={'scope_attempted':0,'scope_returned':0,'scope_rejected':0,
        'decode_attempted':0,'decode_returned':0,'decode_rejected':0}


def core_fragments(which):
    p=ROOT/which/'hepta/hia_safe_core.py';tree=ast.parse(p.read_text(),filename=str(p))
    names={'OPERATIONS','SCALAR_CALL_OPERATIONS','WIDTHS_V2','LIMITS','SCALAR_CALL_LIMITS',
           'SafeCoreRejected','require','_scalar_call_profile'}
    selected=[]
    for node in tree.body:
        if isinstance(node,ast.Assign):
            keys={t.id for t in node.targets if isinstance(t,ast.Name)}
            if keys & names:selected.append(node)
        elif isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in names:selected.append(node)
    namespace={};exec(compile(ast.Module(body=selected,type_ignores=[]),str(p),'exec'),namespace)
    if not names<=namespace.keys():raise RuntimeError('unit source fragment inventory')
    return namespace


def decoder_module(which):
    name='isolated_'+which+'_safe_core_x64';p=ROOT/which/'hepta/hia_safe_core_x64.py'
    spec=importlib.util.spec_from_file_location(name,p);module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module;spec.loader.exec_module(module);return module


def fixture(value=32,count_type='u64',value_type='u64'):
    def param(n,t='u64'):return dict(name=n,type=t)
    def op(n,kind,args,t='u64',attrs=None):
        return dict(op=kind,args=args,out=[param(n,t)],attrs={} if attrs is None else attrs)
    def function(name,params,ops,result):
        return dict(name=name,params=params,returns=['u64'],effects=['trap'],entry='entry',
            blocks=[dict(id='entry',params=copy.deepcopy(params),ops=ops,
                         term=dict(op='ret',values=[result]))])
    helper=function('upper32',[param('x',value_type)],[op('count','const',[],count_type,dict(value=value)),
        op('high','int.shr.checked',['x','count'])],'high')
    main=function('main',[param('x',value_type)],[op('answer','call',['x'],attrs=dict(function='upper32'))],'answer')
    return dict(schema='hepta.hia.program.v8',module='unit_only',exports=['main'],functions=[helper,main])


class CanonicalShapeFixture:
    """Supplies internal profile input shape only; no verifier call is claimed."""
    structured_bytes=None
    def __init__(self,document):self.document=document
    def as_dict(self):return copy.deepcopy(self.document)


def scope(namespace,document):
    COUNTS['scope_attempted']+=1
    try:value=namespace['_scalar_call_profile'](CanonicalShapeFixture(document))
    except namespace['SafeCoreRejected']:
        COUNTS['scope_rejected']+=1;raise
    COUNTS['scope_returned']+=1;return value


def decode(module,data,**kwargs):
    COUNTS['decode_attempted']+=1
    try:value=module.decode(data,**kwargs)
    except module.SafeCoreMachineRejected:
        COUNTS['decode_rejected']+=1;raise
    COUNTS['decode_returned']+=1;return value


BASE=core_fragments('original');PATCH=core_fragments('patched')
BASE_X=decoder_module('original');PATCH_X=decoder_module('patched')


class Controls(unittest.TestCase):
    def test_original_rejects_new_core_and_machine_spelling(self):
        with self.assertRaises(BASE['SafeCoreRejected']):scope(BASE,fixture())
        with self.assertRaises(BASE_X.SafeCoreMachineRejected):decode(BASE_X,b'\x48\xd3\xe8')

    def test_restricted_scope_and_hygienic_repeated_calls(self):
        _,_,m=scope(PATCH,fixture());self.assertEqual((m['source_operation_count'],m['expanded_operations']),(3,2))
        self.assertEqual((m['constant_u64_shr32_source_operations'],m['constant_u64_shr32_expanded_operations']),(1,1))
        d=fixture();ops=d['functions'][1]['blocks'][0]['ops']
        ops.append(dict(op='call',args=['x'],out=[dict(name='second',type='u64')],attrs=dict(function='upper32')))
        _,b,m=scope(PATCH,d);self.assertEqual(m['expanded_operations'],4)
        self.assertEqual(m['constant_u64_shr32_expanded_operations'],2)
        outputs=[o['out'][0]['name'] for o in b['entry']['ops']];self.assertEqual(len(outputs),len(set(outputs)))

    def test_frozen_wide_proposal_scope_only(self):
        data=(ROOT/'retained/COMPARE_U64_PRODUCTS_PROPOSAL.core.json').read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(),'24448f579f54653e3bb8c390eb97161c656386309ff5c1fca4ab09baca142f29')
        _,_,m=scope(PATCH,json.loads(data))
        self.assertEqual((m['source_operation_count'],m['expanded_operations']),(34,50))
        self.assertEqual((m['constant_u64_shr32_source_operations'],m['constant_u64_shr32_expanded_operations']),(5,10))

    def test_count_and_type_rejections(self):
        for value in [0,1,31,33,63,64,-1,32.0,'32',True]:
            with self.subTest(value=repr(value)),self.assertRaises(PATCH['SafeCoreRejected']):scope(PATCH,fixture(value))
        for count_type,value_type in [('u32','u64'),('usize','u64'),('u64','u32'),('u64','usize')]:
            with self.subTest(types=(count_type,value_type)),self.assertRaises(PATCH['SafeCoreRejected']):
                scope(PATCH,fixture(count_type=count_type,value_type=value_type))
        d=fixture();helper=d['functions'][0];helper['params'].append(dict(name='count',type='u64'))
        helper['blocks'][0]['params']=copy.deepcopy(helper['params']);helper['blocks'][0]['ops'].pop(0)
        with self.assertRaises(PATCH['SafeCoreRejected']):scope(PATCH,d)

    def test_default_inventory_and_caps_unchanged(self):
        self.assertEqual(BASE['OPERATIONS'],PATCH['OPERATIONS'])
        self.assertEqual(BASE['LIMITS'],PATCH['LIMITS'])
        self.assertEqual(BASE['SCALAR_CALL_LIMITS'],PATCH['SCALAR_CALL_LIMITS'])
        self.assertNotIn('int.shr.checked',PATCH['OPERATIONS'])
        d=fixture();ops=d['functions'][0]['blocks'][0]['ops']
        for i in range(62):ops.append(dict(op='const',args=[],out=[dict(name='extra'+str(i),type='u64')],attrs=dict(value=0)))
        with self.assertRaises(PATCH['SafeCoreRejected']):scope(PATCH,d)

    def test_exact_new_decode_and_default_rejection(self):
        with self.assertRaises(PATCH_X.SafeCoreMachineRejected):decode(PATCH_X,b'\x48\xd3\xe8')
        decoded=decode(PATCH_X,b'\x48\xd3\xe8',constant_u64_shr32_forms=True)
        self.assertEqual((decoded[0].op,decoded[0].args,decoded[0].size),('shr_rax_cl32',(),3))
        with self.assertRaises(PATCH_X.SafeCoreMachineRejected):decode(PATCH_X,b'\x48\xd3\xe8',constant_u64_shr32_forms=1)
        with self.assertRaises(PATCH_X.SafeCoreMachineRejected):
            PATCH_X.Executor(None,None,[],None,constant_u64_shr32_forms=True)

    def test_wrong_byte_forms_and_truncation_rejected(self):
        bad=['48d3f8','48d3e0','d3e8','49d3e8','4cd3e8','48d3a800000000','48d3','6648d3e8','48d1e8']
        for text in bad:
            with self.subTest(bytes=text),self.assertRaises(PATCH_X.SafeCoreMachineRejected):
                decode(PATCH_X,bytes.fromhex(text),constant_u64_shr32_forms=True)

    def test_unmodeled_flags_remain_rejected(self):
        for cc in [0,1,8,9,10,11,12,13,14,15]:
            data=bytes([0x0f,0x80+cc])+bytes(4)+b'\x90\xc3'
            with self.subTest(condition=cc),self.assertRaises(PATCH_X.SafeCoreMachineRejected):
                decode(PATCH_X,data,constant_u64_shr32_forms=True)
        for data in [b'\x9e',b'\x9f']:
            with self.assertRaises(PATCH_X.SafeCoreMachineRejected):decode(PATCH_X,data,constant_u64_shr32_forms=True)

    def test_old_immediate_shift_decoding_unchanged(self):
        for count in [0,1,31,32,63]:
            for modrm in [0xe0,0xe8]:
                data=bytes([0x48,0xc1,modrm,count]);a=decode(BASE_X,data)[0]
                b=decode(PATCH_X,data,constant_u64_shr32_forms=True)[0]
                self.assertEqual((a.op,a.args,a.size),(b.op,b.args,b.size))


if __name__=='__main__':
    started=time.perf_counter();stream=io.StringIO()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Controls))
    out=dict(schema='pft971240.hia-shr32-non-smt-controls.v1',status='non_smt_units_passed' if result.wasSuccessful() else 'failed',
        methods_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),counts=COUNTS,
        stdout=stream.getvalue(),wall_seconds=time.perf_counter()-started,
        scope='actual isolated source-profile fragment and complete decoder controls; no whole-program admission',
        smt_tests_run=0,required_pinned_z3_qualification_pending=True,
        z3_installed_observed=importlib.util.find_spec('z3') is not None,
        observed_process=dict(cpu_affinity=sorted(os.sched_getaffinity(0)),
            address_space_limit=list(resource.getrlimit(resource.RLIMIT_AS)),
            cpu_seconds_limit=list(resource.getrlimit(resource.RLIMIT_CPU)),python=sys.version),
        whole_checker_imported=False,core_fragment_extraction_used=True,
        native_images_built=0,native_images_loaded=0,hia_service_requests=0)
    with (ROOT/'NON_SMT_CONTROLS_V1.json').open('x') as f:json.dump(out,f,indent=2);f.write('\n')
    print(json.dumps({k:v for k,v in out.items() if k!='stdout'}));sys.exit(0 if result.wasSuccessful() else 1)
