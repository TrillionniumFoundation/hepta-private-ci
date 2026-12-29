"""Revision C verifies a bijection between actual legal, scored and registered support."""
import argparse
from pathlib import Path
from hashlib import sha256
import json
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'b'))
import increment
import port
import assemble
from port import once,A,W
import base64
import lzma

EXTRA='39a85264e70c4782ea313b4ce5209cbf58636f730b439c254c2499133f85ede6'


def load(roots):
    data=increment.load(roots)
    raw=assemble.read(HERE/'extra.json',EXTRA)
    for p,h in json.loads(raw).items():
        b=(roots['main']/p).read_bytes()
        if port.blob(b)!=h:
            raise ValueError(p)
        data['main'][p]=b.decode()
    return data


def patch(data):
    output=increment.patch(data)
    p=A+'ordinary_run.rs'
    s=output[p]
    s=once(s,'pub struct AgentdOrdinaryPortsV1 {','''pub struct AgentdOrdinaryPortsV1 {
    mapping:BoundPromptIds,''')
    s=once(s,'        let (text,guard) = crate::prompt_runtime::bind_registry_text(', '''        let mapping=bind_actions(
            &invocation.request.legal_candidates.candidates,
            &inputs.intuition_request.candidates,
            &inputs.prompt_request.candidates,
        ).map_err(invalid)?;
        let (text,guard) = crate::prompt_runtime::bind_registry_text(''')
    s=once(s,'Some(AgentdOrdinaryPortsV1 {\n            guard,','Some(AgentdOrdinaryPortsV1 {\n            mapping,guard,')
    s=once(s,'pub(crate) struct SelectedWork {','''pub(crate) struct SelectedWork {
    mapping:BoundPromptIds,''')
    s=once(s,'        let text = input.compile(id, budget, self.owner)?;', '''        let prompt = self.mapping.get(id).ok_or("selected action has no prompt")?;
        let text = input.compile(prompt, budget, self.owner)?;''')
    s=once(s,'pub(crate) struct PolicyStage {','''pub(crate) struct PolicyStage {
    mapping:BoundPromptIds,''')
    s=once(s,'registry:self.registry, owner:self.text, sender, prompts:None,','mapping:Arc::clone(&self.mapping), registry:self.registry, owner:self.text, sender, prompts:None,')
    s=once(s,'PolicyStage { owner:Some(self.decision),','PolicyStage { mapping:self.mapping,owner:Some(self.decision),')
    s=once(s,'        let bytes = self.text.try_recv()', '''        let prompt = self.mapping.get(candidate_id).ok_or_else(|| invalid("policy action has no bound prompt"))?;
        let bytes = self.text.try_recv()''')
    s=once(s,'.open(candidate_id, env.objective_digest, env.snapshot_digest,','.open(prompt, env.objective_digest, env.snapshot_digest,')
    output[p]=s+'\n'+(HERE/'link.rs').read_text()
    return output


def pack(roots):
    inputs=load(roots)
    output=patch(inputs)
    for p,t in inputs['main'].items():
        if (roots['latest']/p).read_bytes()!=t.encode():
            raise ValueError('target moved '+p)
    a=assemble.pack(roots).decode()
    bundle=json.loads(lzma.decompress(base64.b64decode(a.split('\nPAYLOAD = "',1)[1].split('"',1)[0])))
    pins=json.loads((HERE/'C.json').read_bytes())
    if {p:port.blob(t.encode()) for p,t in output.items()}!=pins['git_blobs']:
        raise ValueError('modified target')
    enc=lambda b:base64.b64encode(b).decode()
    bundle['patch']={k[9:]:enc(src.encode()) for k,src in output.items()}
    payload=enc(lzma.compress(json.dumps(bundle,sort_keys=True,separators=(',',':')).encode()))
    body=assemble.read(HERE.parent/'isolated.in',assemble.DRIVER).decode()
    body=once(body,'len(patch) == 17 and len(set(patch) - set(entries)) == 5',
              'len(patch) == 19 and len(set(patch) - set(entries)) == 6')
    body=once(once(body,'@@TRIAL@@',pins['candidate_tree']),'@@PAYLOAD@@',payload)
    compile(body,'restore','exec')
    return body.encode()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest']:
        parser.add_argument(k,type=Path)
    for name in ('diff','after-a','after-b','installer'):
        parser.add_argument('--'+name,type=Path)
    args=parser.parse_args()
    roots={k:getattr(args,k) for k in [*port.REVISIONS,'latest']}
    src=load(roots)
    out=patch(src)
    pins=json.loads((HERE/'C.json').read_bytes())
    for path,base,key in ((args.diff,src['main'],'from_main'),
                          (args.after_a,src['main']|port.patch(src),'after_a'),
                          (args.after_b,src['main']|increment.patch(src),'after_b')):
        touched={k:v for k,v in out.items() if v!=base.get(k)}
        delta=port.render(base,touched).encode()
        if sha256(delta).hexdigest()!=pins[key]:
            raise ValueError(key)
        if path:
            with path.open('xb') as f:f.write(delta)
            print(path.name,len(touched),len(delta),sha256(delta).hexdigest())
    script=pack(roots)
    if args.installer:
        with args.installer.open('xb') as f:f.write(script)
    print('installer',len(script),sha256(script).hexdigest())
