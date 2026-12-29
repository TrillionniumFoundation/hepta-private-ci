"""Explicit allowlist package of actual 28-coordinate weights and the host-clock task."""
import json
from pathlib import Path
import shutil
import sys
import zipfile

HERE=Path(__file__).resolve().parent


def main(root):
    bindings=json.loads((root/'BINDINGS.json').read_text())
    sys.path.insert(0,bindings['frozen_repository'])
    from native_loader import sha
    target=root/'desktop_bundle'
    target.mkdir()
    names=[]
    def copy(source,name):
        path=target/name
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,path)
        names.append(name)
    for name in ('desktop_monotonic.py','provider.py','runtime.py','native_loader.py','export_heads.py','hia_worker.py'):
        copy(HERE/name,name)
    frozen=Path(bindings['frozen_repository'])/'tools/hcsn/stem_cell_20261229'
    for name,expected in bindings['frozen_source_sha256'].items():
        assert sha(frozen/name)==expected
        copy(frozen/name,'tools/hcsn/stem_cell_20261229/'+name)
    for model in bindings['models']:
        copy(root/model['weights_path'],model['weights_path'])
    for name,expected in bindings['native_sha256'].items():
        source=Path(bindings['native_artifact'])/name
        assert sha(source)==expected
        copy(source,'native/'+name)
    copy(root/'BINDINGS.json','BINDINGS.json')
    protocol=dict(schema='hepta.hcsn.growth-runtime.desktop-protocol.v1',
        task_text='hepta growth clock verified',window_title='hepta_hcsn_85cbbb_growth_monotonic',
        required_actions=['WAIT','OBSERVE','ACT'],
        freshness_contract='age comes from original ready receipt then explicit independent observation acknowledgment; strict age >2 seconds',
        time_contract='first grant 0.25 s, then an explicit experimenter grant 20 s; whole action+receipt bound 5 s enforced by host',
        signals='risk=0 owned test environment; evidence=entry_exists from GUI acknowledgment; progress=0 until submit; uncertainty=0 explicit schema; budget=1 permission',
        effects='new Xvfb only; exact owned window focus, task-text key events and Return; no existing user windows',
        independent_tasks=1,new_manual_rules=2,optimizer_steps=0,backward_calls=0)
    (target/'PROTOCOL.json').write_text(json.dumps(protocol,indent=2)+'\n')
    names.append('PROTOCOL.json')
    manifest=dict(schema='hepta.hcsn.growth-runtime.desktop-source-manifest.v1',inputs={n:sha(target/n) for n in names},
        original_runtime_protocol_sha256=sha(root/'PROTOCOL.json'))
    (target/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    names.append('SOURCE_MANIFEST.json')
    archive=root/'DESKTOP_INPUT_BUNDLE.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name in names:z.write(target/name,name)
    print(json.dumps(dict(bundle=str(archive),bytes=archive.stat().st_size,sha256=sha(archive),files=len(names))))


if __name__=='__main__':main(Path(sys.argv[1]).resolve())
