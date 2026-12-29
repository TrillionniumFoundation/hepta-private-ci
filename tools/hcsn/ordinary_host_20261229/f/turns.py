"""Close a receiver-drop race without treating an in-memory enqueue as execution."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import argparse
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'c'))
import checks
import candidate
import port

def change(src):
    out=candidate.patch(src)
    key=port.A+'ordinary_run.rs'
    body=out[key]
    assert body.count('output: mpsc::Sender<AgentdAdmittedTurnV1>')==3
    body=body.replace('output: mpsc::Sender<AgentdAdmittedTurnV1>','output: Arc<TurnQueue<AgentdAdmittedTurnV1>>')
    def replace(a,b):
        nonlocal body
        body=port.once(body,a,b)
    replace('let (output, input) = mpsc::channel(capacity);','let (output, input) = TurnQueue::bounded(capacity);')
    replace('permit: mpsc::OwnedPermit<AgentdAdmittedTurnV1>,','permit: tokio::sync::OwnedSemaphorePermit,')
    replace('''let permit = self.output.clone().try_reserve_owned()
            .map_err(|_| invalid("no native handoff capacity"))?;''','let permit = self.output.reserve().map_err(invalid)?;')
    replace('let _sender = pending.permit.send(AgentdAdmittedTurnV1 {','''self.output.enqueue(pending.permit, |_slot| AgentdAdmittedTurnV1 {
            _slot,''')
    replace('''            bytes:pending.bytes, exact:pending.exact,
        });''','''            bytes:pending.bytes, exact:pending.exact,
        }).map_err(invalid)?;''')
    replace('pub struct AgentdAdmittedTurnV1 {','''pub struct AgentdAdmittedTurnV1 {
    _slot:tokio::sync::OwnedSemaphorePermit,''')
    out[key]=body+'\n'+(HERE/'queue.rs').read_text()
    return out

def files(roots):
    data=checks.files(roots)
    data['src/lib.rs']+='\nmod queue;\n'
    data['src/queue.rs']=(HERE/'queue.rs').read_text()+'\n#[cfg(test)]\n#[path="queue_tests.rs"]\nmod tests;\n'
    data['src/queue_tests.rs']=(HERE/'tests.rs').read_text()
    return data

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in port.REVISIONS: parser.add_argument(k,type=Path)
    parser.add_argument('--script',type=Path)
    parser.add_argument('--after-c',type=Path)
    parser.add_argument('--diff',type=Path)
    a=parser.parse_args()
    roots={k:getattr(a,k) for k in port.REVISIONS}
    src=candidate.load(roots)
    out=change(src)
    before=candidate.patch(src)
    data=files(roots)
    print(sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest())
    if a.script:
        with a.script.open('x') as f:f.write(checks.script(data))
    for dest,base in ((a.after_c,before),(a.diff,src['main'])):
        changed={p:v for p,v in out.items() if base.get(p)!=v}
        delta=port.render(base,changed).encode()
        print(len(changed),len(delta),sha256(delta).hexdigest())
        if dest:
            with dest.open('xb') as f:f.write(delta)
