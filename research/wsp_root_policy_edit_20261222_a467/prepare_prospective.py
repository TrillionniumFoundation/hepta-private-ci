"""Prepare a pinned development-only coordinator qualification bundle."""
import argparse
from pathlib import Path
import zipfile
import common as c


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--version',required=True)
    args=parser.parse_args()
    assert args.version.isalnum()
    base='/tmp/wsp-neuron-a467-20261222/prospective_'+args.version
    root=c.HERE
    names=('prospective_common.py','prospective_worker.py','prospective_coordinator.py',
           'prospective_statistics.py','bootstrap_pmf.py','root_eval.py')
    payload={name:(root/name).read_bytes() for name in names}
    fixture_name='PROSPECTIVE_FIXTURE16.private.json'
    payload[fixture_name]=(root/fixture_name).read_bytes()
    runtime=c.load(root/'ROG_QUALIFICATION_RECEIPT.json')
    with zipfile.ZipFile(root/'CLOUD_MATERIALS_V1.private.zip') as archive:
        material_pin=c.pin(archive.read('MATERIALS_MANIFEST.json'))
    p=dict(schema='hepta-neuron-confirmation1024-v1',mode='development_fixture',
        namespace='wsp-neuron-a467-prospective-fixture16-'+args.version,
        output_root=base+'/output',materials='/tmp/wsp-neuron-a467-20261222/rog_qualification/evaluation_16/materials',
        materials_manifest=material_pin,materials_wire_bytes=1454571,
        fixture=dict(file=base+'/code/'+fixture_name,**c.pin(payload[fixture_name])),
        runtime=dict(python=runtime['python'],numpy=runtime['numpy']),
        code_files={name:c.pin(payload[name]) for name in names},
        batch_size=16,sample=dict(worlds=16,iid=8,ood=8),
        caps=dict(CPU_seconds=3600,wall_seconds=7200,storage_bytes=64*1024**2),
        candidate_reselection=False,entropy_calls=0,formal_confirmation=False)
    payload['FIXTURE_PROTOCOL.json']=c.encoded(p)
    bundle=root/('PROSPECTIVE_'+args.version+'.private.zip')
    with bundle.open('xb') as stream:
        with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for name,raw in sorted(payload.items()): archive.writestr(name,raw)
            archive.writestr('BUNDLE_MANIFEST.json',c.encoded({name:c.pin(raw) for name,raw in payload.items()}))
    receipt=dict(schema='hepta-neuron-prospective-fixture-package-v1',version=args.version,
        bundle=c.pin(bundle.read_bytes()),remote_root=base,
        protocol=c.pin(payload['FIXTURE_PROTOCOL.json']),code_files=p['code_files'],
        entropy_calls=0,new_worlds=0,formal_confirmation=False)
    c.save(root/('PROSPECTIVE_'+args.version+'_RECEIPT.json'),receipt)
    print(receipt)


if __name__=='__main__': main()
