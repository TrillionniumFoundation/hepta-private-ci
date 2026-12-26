"""Freeze one bounded actual-world alpha compilation without running it."""
import ast
import inspect
import io
import json
import sys
import zipfile
from fractions import Fraction as F
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import io_tools as c


def ast_pin(raw,names,constants):
    nodes = [node for node in ast.parse(raw).body if
        isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in names or
        isinstance(node,ast.Assign) and len(node.targets)==1 and
        isinstance(node.targets[0],ast.Name) and node.targets[0].id in constants]
    options = dict(include_attributes=False)
    if 'show_empty' in inspect.signature(ast.dump).parameters:options['show_empty']=True
    return c.pin(ast.dump(ast.Module(body=nodes,type_ignores=[]),**options).encode())


def main():
    risk = c.load(HERE.parent/'risk159_v1/PROTOCOL.json')
    dataset = c.load(HERE.parent/'development_inputs_v1/DATASET.json',risk['dataset'])
    case = dataset['cases'][0]
    assert case['name'] == 'development_000'
    world_path = HERE.parent/'development_inputs_v1'/case['world']['file']
    world_raw,world = c.read(world_path,case['world']),c.load(world_path,case['world'])
    prepared = c.load(HERE.parent/'risk159_v1/PREPARATION_RESULT.json')
    case_pin = prepared['cases'][0]['case']
    first_case = c.load(Path(risk['preparation_output'])/case_pin['file'],case_pin)
    selections = [('initial',0),
        ('pending',next(i for i,s in enumerate(world['states']) if s['pending'] is not None and s['tick']<=4)),
        ('broken',next(i for i,s in enumerate(world['states']) if s['broken'] and s['tick']<=4))]
    roots = [dict(label=label,state=i,fee=str(min(F(f) for j,f in first_case['keys'] if j==i))) for label,i in selections]
    original = HERE.parents[1]/'root/transfer/qp_originals/materials/source_closure/selected/event/inputs/original_sources'
    files = {'model.json.gz':c.read(HERE.parent/'inputs/e6.json.gz',risk['parent']),
        'world.json.gz':world_raw,'joint_task.py':c.read(original/'joint_task.py'),
        'joint_deploy.py':c.read(original/'joint_deploy.py'),
        'code/compiler.py':c.read(HERE/'compiler.py'),'code/runner.py':c.read(HERE/'runner.py'),
        'code/quantize.py':c.read(HERE/'quantize.py'),
        'code/io_tools.py':c.read(HERE.parent/'io_tools.py',risk['shared_files']['io_tools.py']),
        'code/risk_graph.py':c.read(HERE.parent/'risk159_v1/risk_graph.py',risk['source_files']['risk_graph.py'])}
    metadata = dict(roots=roots,model=c.pin(files['model.json.gz']),world=c.pin(world_raw),
        joint_source=c.pin(files['joint_task.py']),deploy_source=c.pin(files['joint_deploy.py']),
        joint_AST=ast_pin(files['joint_task.py'],['validate_public','initial','legal','due_request','successor'],['SCHEMA']),
        prior_AST=ast_pin(files['joint_deploy.py'],['prior_mass'],[]),canonical_fees_source=case_pin,
        original_worlds_source=risk['dataset'],new_worlds=0)
    files['INPUT_METADATA.private.json'] = c.encoded(metadata)
    for name,raw in files.items():
        if name.endswith('.py'):ast.parse(raw)
    manifest = dict(schema='hepta-alpha33-input-closure-v1',files={name:c.pin(raw) for name,raw in files.items()})
    files['MANIFEST.json'] = c.encoded(manifest)
    output = io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,raw in sorted(files.items()):
            info = zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16
            archive.writestr(info,raw)
    folder = Path('/tmp/wsp-alpha-value-input-7b12-v2');folder.mkdir(exist_ok=False)
    archive_pin = c.save(folder,'ALPHA_INPUT.private.zip',output.getvalue(),binary=True)
    scientific_files = ['compiler.py','runner.py','quantize.py','freeze.py','launcher.py.in','CONTRACT.zh.md','MATHEMATICS.zh.md','qualify_export.py']
    p = dict(schema='hepta-alpha33-two-step-contract-v2',eta=risk['risk']['eta'],
        lambda_hinge='5',cost_per_inclusive_decision='1/100',dimensions=33,
        roots=[dict(label=label,state=i) for label,i in selections],depth=2,target_tick=6,
        input_archive={k:archive_pin[k] for k in ('bytes','sha256')},input_manifest=c.pin(files['MANIFEST.json']),
        original_risk_contract=c.pin(c.read(HERE.parent/'risk159_v1/PROTOCOL.json')),
        source_files={name:c.pin(c.read(HERE/name)) for name in scientific_files},
        export_qualification=c.pin(c.read(HERE/'EXPORT_QUALIFICATION.json')),
        model=risk['parent'],first_world=case['world'],
        reference_law='exact row-normalized F64 checkpoint transitions/confusion; new arithmetic reference',
        coefficients='exact Fraction, no gradient or belief-selected fitting',
        tests_per_root=['33 simplex vertices','uniform','same reference posterior from original history'],
        pruning='only exact duplicate vectors within the same root action',
        limits=dict(vectors_per_node=4096,vectors_per_root=16384,nodes_per_root=4096,
            Fraction_bits=65536,CPU_soft=240,CPU_hard=260,wall=300,AS=2*1024**3,artifact=4*1024**2),
        coefficient_export=dict(scale=1<<48,part_rows=5900,parts_per_root=3,
            vector_bytes=528,part_header_bytes=16,part_maximum_bytes=3115216,
            metadata_maximum_bytes=3*1024**2,all_scientific_artifacts_maximum_bytes=43778192,
            compression='none; bounds before and after storage are identical',
            exact_stream='canonical normalized Fraction binary, ordered nodes/actions/vectors; SHA and widths retained',
            rounding='exact floor/ceil with per-coefficient Fraction enclosure checks',
            missing_or_bad_part='reject entire root; no partial-vector acceptance',empty_parts='required valid16byte count0 header'),
        no_new_256_reads=True,no_new_worlds=True,source_method_is_new_architecture=True,
        full_177_quality_or_global_NDU_claim=False,
        request_id='wsp25-7b12-alpha33-two-step-v2',
        predecessor_unexecuted=c.pin(c.read(HERE.parent/'alpha_value_v1/NOT_EXECUTED_RECEIPT.json')),
        artifacts=['SUMMARY.json','RESULT.json']+['HEAD_ROOT'+str(i)+'.private.json' for i in range(3)]+
            ['ROOT'+str(i)+'_PART'+str(j)+'.q48le' for i in range(3) for j in range(3)],
        status_at_freeze='no alpha compilation or Bayes qualification executed')
    c.save(HERE,'PROTOCOL.json',p)
    source = c.read(HERE/'launcher.py.in').decode()
    marker = 'PROTOCOL = None  # REPLACED_PROTOCOL'
    assert source.count(marker)==1
    source = source.replace(marker,'PROTOCOL = json.loads('+repr(c.encoded(p).decode())+')')
    ast.parse(source)
    source_pin = c.save(HERE,'SOURCE.py',source.encode(),binary=True)
    receipt = dict(schema='hepta-alpha33-build-v2',source=source_pin,protocol=c.pin(c.read(HERE/'PROTOCOL.json')),
        input=dict(path=str(folder/'ALPHA_INPUT.private.zip'),**archive_pin),
        input_files=len(files),uncompressed_input_bytes=sum(map(len,files.values())),
        new_Actor_calls=0,new_alpha_compilations=0,new_Bayes_qualifications=0,new_worlds=0)
    c.save(HERE,'BUILD_RECEIPT.json',receipt)
    print(c.encoded(receipt).decode())


if __name__ == '__main__':main()
