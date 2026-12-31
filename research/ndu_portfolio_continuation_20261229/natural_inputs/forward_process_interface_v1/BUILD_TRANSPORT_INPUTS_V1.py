"""Build the reviewed source-only bundle; never import Torch or execute a model."""
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import zlib

BASE=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
SOURCE=BASE/'natural_inputs/forward_process_interface_v1'
STAGE=BASE/'execution/real_forward_interface_v1'
PRIVATE=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/private-inputs/forward-process-20261229-v1')
CANDIDATE_SHA='ca9656949a13f5b1f6687746845434e7f514f8d6f674af5dfe85e7f548cfff61'
TEMPLATE_SHA='e58a62df5ab8294f98af9c16948574a76c106f1be35969e416f933c568f3b693'
INPUT_SHA='b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    os.umask(0o077)
    template=(SOURCE/'FORWARD_TRANSPORT_TEMPLATE_V1.py').read_bytes()
    assert len(template)==7537 and sha(template)==TEMPLATE_SHA
    candidate_raw=(SOURCE/'FORWARD_SOURCE_CANDIDATE_V2.json').read_bytes()
    assert sha(candidate_raw)==CANDIDATE_SHA
    candidate=json.loads(candidate_raw)
    sources={}

    def add(relative,path,expected,size=None):
        key='science_repo/'+relative
        assert key not in sources and '..' not in Path(relative).parts and not Path(relative).is_absolute()
        raw=path.read_bytes()
        assert sha(raw)==expected,str(path)
        if size is not None:
            assert len(raw)==size
        if path.suffix=='.py':
            ast.parse(raw)
        sources[key]=dict(bytes=len(raw),sha256=expected,base64=base64.b64encode(raw).decode())

    canonical=candidate['canonical_repository_directory']
    for row in candidate['files']:
        add(canonical+'/'+row['name'],SOURCE/row['name'],row['sha256'],row['bytes'])
    add(canonical+'/FORWARD_SOURCE_CANDIDATE_V2.json',SOURCE/'FORWARD_SOURCE_CANDIDATE_V2.json',CANDIDATE_SHA)
    for row in candidate['dependencies']:
        relative=row['path']
        if relative.startswith('experiments/'):
            path=BASE/'shared_forward_budget_v1/science_repo'/relative
        elif relative.startswith('tools/'):
            path=BASE/'execution/speech_state_actual_rog_v2/public_review/source/science_repo'/relative
        else:
            path=BASE/'natural_inputs'/relative.split('natural_inputs/',1)[1]
        add(relative,path,row['sha256'])
    manifest_raw=(PRIVATE/'INPUT_MANIFEST.json').read_bytes()
    assert len(manifest_raw)==4038 and sha(manifest_raw)==INPUT_SHA
    inputs=json.loads(manifest_raw)['files']
    inputs['INPUT_MANIFEST.json']=dict(bytes=len(manifest_raw),sha256=sha(manifest_raw))
    for name,row in inputs.items():
        path=PRIVATE/name
        raw=path.read_bytes()
        assert Path(name).name==name and len(raw)==row['bytes'] and sha(raw)==row['sha256']
        assert not path.is_symlink() and path.stat().st_nlink==1 and path.stat().st_mode & 0o777==0o600
    assert len(inputs)==10 and sum(row['bytes'] for row in inputs.values())==1553084
    packet=dict(schema='hepta.real-forward-transport-inputs.v1',sources=sources,
                private_inputs=inputs,source_candidate_sha256=CANDIDATE_SHA)
    encoded=base64.b64encode(zlib.compress(json.dumps(packet,sort_keys=True,separators=(',',':')).encode(),9)).decode()
    text=template.decode()
    assert text.count('PACKET_B64=None')==1
    bundle=text.replace('PACKET_B64=None','PACKET_B64='+repr(encoded),1).encode()
    ast.parse(bundle)
    assert len(bundle)<=256*1024
    STAGE.mkdir(parents=True,exist_ok=False)
    (STAGE/'TRANSPORT_TEMPLATE.py').write_bytes(template)
    (STAGE/'source.py').write_bytes(bundle)
    request='ndu-portfolio-ca8ebade3ce1-real-forward-20261229-v1'
    private_manifest=dict(schema='hepta-private-input-manifest-v1',owning_task=request,is_private=True,
        license_name='Public-domain text; MIT Fashion-MNIST; CC-BY-SA-4.0 FSDD; task-private checkpoints',
        total_bytes=1553084,files=[dict(name=name,path=str(PRIVATE/name),**row) for name,row in sorted(inputs.items())])
    raw=(json.dumps(private_manifest,sort_keys=True,indent=2)+'\n').encode()
    (STAGE/'PRIVATE_INPUT_MANIFEST.json').write_bytes(raw)
    os.chmod(STAGE/'PRIVATE_INPUT_MANIFEST.json',0o600)
    freeze=dict(schema='hepta.real-forward-transport-source-freeze.v1',source_candidate_sha256=CANDIDATE_SHA,
        transport_template=dict(bytes=len(template),sha256=TEMPLATE_SHA),source_py=dict(bytes=len(bundle),sha256=sha(bundle)),
        source_identities={name:{k:v for k,v in row.items() if k!='base64'} for name,row in sources.items()},
        private_input_manifest=dict(bytes=len(raw),sha256=sha(raw)),private_input_identities=inputs,
        request_id=request,science_seconds=240,contract_seconds=600,model_execution=False)
    frozen=(json.dumps(freeze,sort_keys=True,indent=2)+'\n').encode()
    (STAGE/'SOURCE_FREEZE.json').write_bytes(frozen)
    print(json.dumps(dict(stage=str(STAGE),source_py=freeze['source_py'],source_freeze_bytes=len(frozen),
        source_freeze_sha256=sha(frozen),source_count=len(sources),private_input_count=len(inputs),
        private_input_manifest=freeze['private_input_manifest'],model_execution=False)))


if __name__=='__main__':
    main()
