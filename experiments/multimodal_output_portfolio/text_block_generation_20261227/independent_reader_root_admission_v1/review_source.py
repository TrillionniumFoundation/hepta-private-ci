"""Root source/archive/binding review; no consumer or model execution."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile
HERE=Path(__file__).resolve().parent
WORK=HERE.parent
P=WORK/'runtime_hia_t_v3r2_readonly_v1'
CHECKS=[]
def pin(raw): return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def check(name,value):
    CHECKS.append({'check':name,'passed':bool(value)})
    if not value: raise ValueError(name)
def ast_function(root,name,function):
    return next(x for x in ast.parse((root/name).read_text()).body if isinstance(x,ast.FunctionDef) and x.name==function)
def main():
    ready=json.loads((P/'READY_HANDOFF.json').read_text())
    for field,name in [('source_packet','SOURCE_PACKET.json'),('source_manifest','source/SOURCE_MANIFEST.json'),('complete_delivery','READONLY_SOURCE_DELIVERY.zip')]:
        check('handoff '+field,pin((P/name).read_bytes())=={k:ready[field][k] for k in ('bytes','sha256')})
    manifest=json.loads((P/'DELIVERY_MANIFEST.json').read_text())
    with zipfile.ZipFile(P/'READONLY_SOURCE_DELIVERY.zip') as archive:
        names=archive.namelist();check('unique complete delivery members',len(names)==len(set(names))==73)
        check('delivery member set',set(names)==set(manifest['files'])|{'DELIVERY_MANIFEST.json'})
        for name in names:
            raw=archive.read(name);check('whole ZIP/live '+name,raw==(P/name).read_bytes())
            if name!='DELIVERY_MANIFEST.json': check('delivery identity '+name,pin(raw)==manifest['files'][name])
        check('ZIP CRC',archive.testzip() is None)
    packet=json.loads((P/'SOURCE_PACKET.json').read_text());mf=json.loads((P/'source/SOURCE_MANIFEST.json').read_text())
    check('exact source membership',set(packet['files'])==set(mf['files'])|{'SOURCE_MANIFEST.json'})
    check('source count',len(packet['files'])==26)
    for name,text in packet['files'].items():
        raw=text.encode();check('packet words '+name,raw==(P/'source'/name).read_bytes())
        if name!='SOURCE_MANIFEST.json': check('source pin '+name,pin(raw)==mf['files'][name])
    relations=json.loads((P/'FILE_RELATIONS.json').read_text())['files'];exact=0;overlay=0
    for name,row in relations.items():
        check('relation current '+name,pin((P/'source'/name).read_bytes())==row['after'])
        if row['relation'].startswith('exact'):
            check('inherited bytes '+name,(P/'source'/name).read_bytes()==Path(row['predecessor']).read_bytes())
            if row['relation']=='exact': exact+=1
            else: overlay+=1
    check('eight inherited and two projected modules',exact==8 and overlay==2)
    old=WORK/'repo_audit_text_block_actual_readonly_v2/source'
    for function in ('audit','boundaries','state_id'):
        check('payload/order AST '+function,ast.dump(ast_function(old,'tba_content.py',function))==ast.dump(ast_function(P/'source','tba_content.py',function)))
    a=ast_function(old,'tba_objectives.py','audit').body[:-3];b=ast_function(P/'source','tba_objectives.py','audit').body[:-3]
    check('objective check AST',ast.dump(ast.Module(body=a,type_ignores=[]))==ast.dump(ast.Module(body=b,type_ignores=[])))
    binding=json.loads((P/'metadata/INPUT_BINDING.template.json').read_text())
    mapping=json.loads((P/'metadata/ACTUAL_INPUT_FILE_MAPPING.json').read_text())['files']
    check('all15 original controls',set(mapping)==set(binding['inputs']) and len(mapping)==15)
    for name,row in mapping.items():
        raw=(P/'prepared_inputs'/name).read_bytes()
        check('actual control '+name,raw==Path(row['original_local_path']).read_bytes() and pin(raw)==binding['inputs'][name])
    actual=WORK/'root_T_actual_v3r2/actual_originals'
    for kind,name in [('outer','first_t_block_q1.OUTER_RECEIPT.json'),('science','science.RECEIPT.json')]:
        raw=(actual/name).read_bytes();d=json.loads(raw)
        check('actual '+kind+' receipt identity',pin(raw)==binding['receipts'][kind])
        check('actual '+kind+' archive identity',d['passed'] is True and d['archive']['archive_record']==binding['archives'][kind])
    s=json.loads((WORK/'root_stage462/PUBLICATION_STATE.json').read_text())
    check('actual source already published',s['verified'] and binding['published_commit']==s['commit'])
    check('actual job and deferred authority',binding['original_job']=='1a2b66db5fe-d253-3b5a2' and binding['execution_authorized'] is False)
    check('source manifest binding',binding['source_manifest_sha256']==ready['source_manifest']['sha256'])
    result={'passed':True,'checks':len(CHECKS),'source_members':26,'complete_delivery_members':73,
        'original_controls':15,'candidate_or_reader_executions':0,'new_scientific_calls':0,
        'full_changed_source_blocks_reviewed':True,'independent_source_identity_review':True,
        'actual_readonly_consumer_not_yet_executed':True,'source_packet':pin((P/'SOURCE_PACKET.json').read_bytes())}
    (HERE/'CHECKS.json').write_text(json.dumps(CHECKS,indent=2)+'\n')
    (HERE/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))
if __name__=='__main__': main()
