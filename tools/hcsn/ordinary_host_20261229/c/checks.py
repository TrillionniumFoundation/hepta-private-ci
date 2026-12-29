"""Run real optimizer, compiler, binding validators and support mapping in a small package."""
import argparse
from pathlib import Path
import json
import base64
import bz2
import candidate
import port
import offline
import real_checks
import assemble

HERE=Path(__file__).resolve().parent


def files(roots):
    data=real_checks.inputs(roots['main'])
    output=candidate.patch(candidate.load(roots))
    ordinary=output[port.A+'ordinary_run.rs']
    worker=ordinary[ordinary.index('pub(crate) struct SelectedWork'):ordinary.index('pub(crate) struct PolicyStage')]
    s=data['channel_tests.rs']
    s=port.once(s,'let mut worker=SelectedWork{registry:v.registry,owner:bytes,sender,prompts:None};',
            '''let mapping=std::sync::Arc::new(v.prompts.candidates.iter()
               .map(|p|(p.candidate_id.clone(),p.candidate_id.clone())).collect());
    let mut worker=SelectedWork{mapping,registry:v.registry,owner:bytes,sender,prompts:None};''')
    data['channel_tests.rs']=s+'\n'+(HERE/'link_tests.rs').read_text()
    data['ordinary_run.rs']=ordinary
    result=offline.prepare(data)
    assert worker in result['src/selected_request.rs']
    result['src/selected_request.rs']+='\n'+(HERE/'link.rs').read_text()
    result['src/lib.rs']=port.once(result['src/lib.rs'],'mod selected_request;', 'mod selected_request; mod registered;')
    pins=json.loads(assemble.read(HERE/'extra.json',candidate.EXTRA))
    for name,struct,prefix in (
        ('intelligence','LegalActionCandidateV1','Digest32,StableId'),
        ('intuition','CalibratedActionCandidateV1','Digest32,FixedQ32,ProbabilityQ32,StableId')):
        p=next(p for p in pins if '/hepta-'+name+'/' in p)
        b=(roots['main']/p).read_bytes()
        assert port.blob(b)==pins[p]
        s=b.decode()
        pos=s.index('pub struct '+struct+' {')
        t=s[s.rindex('#[derive(',0,pos):s.index('\n}',pos)+2]
        project='hepta-'+name
        result[project+'/src/lib.rs']='use codex_hepta_types::{'+prefix+'};\n'+t+'\n'
        result[project+'/Cargo.toml']=(
            '[package]\nname="codex-'+project+'"\nversion="0.0.0"\nedition="2024"\n[dependencies]\n'
            'codex-hepta-types={path="../hepta-types"}\n')
        result['Cargo.toml']+='codex-'+project+'={path="'+project+'"}\n'
    return result


def script(data):
    source=(HERE.parent/'offline.py').read_text().split("if __name__==")[0]
    source=port.once(source,'    files=prepare(inputs)','    files=inputs')
    encoded=base64.b64encode(bz2.compress(json.dumps(data).encode())).decode()
    return source+'\nexecute(json.loads(bz2.decompress(base64.b64decode("'+encoded+'"))))\n'


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in port.REVISIONS:
        parser.add_argument(k,type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    data=files({k:getattr(args,k) for k in port.REVISIONS})
    body=script(data)
    compile(body,'selected','exec')
    with args.output.open('x') as f:f.write(body)
