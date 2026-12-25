"""Freeze hashes and a bounded private archive. Does not import study code."""
import ast
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import stat
import zipfile


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False)+'\n').encode()


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    root = Path(__file__).resolve().parent
    if (root/'SOURCE_FREEZE.json').exists(): raise FileExistsError('Existing frozen identity; do not rebuild')
    protocol = json.loads((root/'PROTOCOL.json').read_bytes())
    references = json.loads((root/'INPUT_REFERENCES.json').read_bytes())
    public_inputs = {'schema':'hepta-known-law-input-pins-v1', 'files':{}}
    payload = {}
    for name, record in sorted(references['files'].items()):
        body = Path(record['source']).read_bytes()
        expected = {key:record[key] for key in ('bytes','sha256')}
        if pin(body) != expected: raise ValueError('ORIGINAL_INPUT_PIN_'+name)
        public_inputs['files'][name] = expected
        payload['inputs/'+name] = body
    (root/'INPUT_PINS.json').write_bytes(encode(public_inputs))
    modules = ['lp_core.py','input_adapter.py','codec_slots.py','codec_pmf.py','reference_dual.py',
               'qualification.py','evidence.py','proposal.py','driver.py']
    imports = set()
    for name in modules:
        body = (root/name).read_bytes()
        tree = ast.parse(body,filename=name)
        for node in ast.walk(tree):
            if isinstance(node,ast.Import): imports.update(alias.name.split('.')[0] for alias in node.names)
            if isinstance(node,ast.ImportFrom) and node.module: imports.add(node.module.split('.')[0])
        payload['code/'+name] = body
    for name in ('PROTOCOL.json','INPUT_PINS.json'):
        payload['code/'+name] = (root/name).read_bytes()
    own = {Path(name).stem for name in modules}
    allowed = {'fractions','hashlib','json','math','os','pathlib','signal','sys','time','struct',
               'numpy','scipy','threadpoolctl','warnings'}
    if imports-own-allowed: raise ValueError('UNDECLARED_IMPORT_CLOSURE_'+str(imports-own-allowed))
    manifest = {'schema':'hepta-known-law-budget-private-inputs-v1','request_id':protocol['request_id'],
                'files':{name:pin(body) for name,body in sorted(payload.items())}}
    manifest_raw = encode(manifest)
    archive = io.BytesIO()
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as target:
        for name,body in sorted({**payload,'MANIFEST.json':manifest_raw}.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,12,25,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED;info.create_system=3
            info.external_attr=(stat.S_IFREG|0o600)<<16
            target.writestr(info,body,compresslevel=9)
    archive_raw=archive.getvalue()
    if len(archive_raw)>4*1024**2 or sum(map(len,payload.values()))+len(manifest_raw)>4*1024**2:
        raise ValueError('FROZEN_PRIVATE_INPUT_BOUNDS')
    (root/'LP_INPUTS.private.zip').write_bytes(archive_raw)
    source=(root/'entry_template.py.in').read_text()
    values={'REQUEST_ID':protocol['request_id'],'ARCHIVE_SHA256':pin(archive_raw)['sha256'],
            'ARCHIVE_BYTES':str(len(archive_raw)),'MANIFEST_SHA256':pin(manifest_raw)['sha256'],
            'PAYLOAD_COUNT':str(len(payload))}
    for key,value in values.items(): source=source.replace('@@'+key+'@@',value)
    if '@@' in source: raise ValueError('UNBOUND_SOURCE_TEMPLATE')
    source_raw=source.encode();ast.parse(source_raw,filename='SOURCE.py')
    if len(source_raw)>262144: raise ValueError('COLAB_SOURCE_LIMIT')
    (root/'SOURCE.py').write_bytes(source_raw)
    preflight={'schema':'hepta-known-law-static-build-v1','new_scientific_calls':0,
               'payload_members':len(payload),'input_files':len(public_inputs['files']),
               'input_bytes':sum(x['bytes'] for x in public_inputs['files'].values()),
               'uncompressed_archive_bytes':sum(map(len,payload.values()))+len(manifest_raw),
               'private_archive':pin(archive_raw),'source':pin(source_raw),
               'manifest':pin(manifest_raw),'complete_direct_import_roots':sorted(imports),
               'external_numeric_dependencies':['numpy','scipy','threadpoolctl'],
               'source_import_or_qualification_executed':False}
    (root/'STATIC_BUILD_RECEIPT.json').write_bytes(encode(preflight))
    frozen=[]
    for path in sorted(root.iterdir()):
        if path.is_file() and path.name!='LP_INPUTS.private.zip':
            body=path.read_bytes()
            if path.suffix=='.py':ast.parse(body,filename=path.name)
            frozen.append({'file':path.name,**pin(body)})
    freeze={'schema':'hepta-known-law-budget-source-freeze-v1','request_id':protocol['request_id'],
            'at_utc':datetime.now(timezone.utc).isoformat(),'status':'NOT_EXECUTED',
            'files':frozen,'private_archive':pin(archive_raw),
            'new_LP_or_DP_or_qualification_calls':0}
    (root/'SOURCE_FREEZE.json').write_bytes(encode(freeze))
    print(json.dumps({'source_freeze':pin((root/'SOURCE_FREEZE.json').read_bytes()),**preflight},sort_keys=True))


if __name__=='__main__':main()
