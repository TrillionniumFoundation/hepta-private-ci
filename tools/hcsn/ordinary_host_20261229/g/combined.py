"""Integrate explicit token pricing and turn queue, with tests in the real Agentd modules."""
from pathlib import Path
import argparse
import sys
import json
import re
import textwrap
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'f'))
sys.path.insert(0,str(HERE.parent/'e'))
import turns
import units
import checks
import candidate
import port
from port import A

NAME='int02_ordinary_091'
ORD=A+'ordinary_run.rs'
REG=A+'prompt_runtime_registry.rs'

def tests(roots):
    data=units.linked(roots)
    selected=data['src/selected_tests.rs']
    selected=port.once(selected,'use super::*;', '''use super::*;
use codex_hepta_context_compiler::{ContextRole, ContextItem, compile};
use codex_hepta_prompt_optimizer::{PromptCandidate,optimize};''')
    return {
        (ORD,'selection'):selected,
        (REG,'registration'):data['src/registered_tests.rs'],
        (ORD,'queue'):(HERE.parent/'f/tests.rs').read_text(),
    }

def test_names(roots):
    names=[]
    for (p,part),text in tests(roots).items():
        prefix='ordinary_run' if p==ORD else 'prompt_runtime::registry_read'
        for case in re.findall(r'#\[test\]\s*fn\s+([a-z0-9_]+)\(',text):
            names.append(prefix+'::'+NAME+'_'+part+'::'+case)
    if len(names)!=20 or len(set(names))!=20:
        raise ValueError('unexpected test suite')
    return sorted(names)

def change(roots):
    src=candidate.load(roots)
    out=turns.change(src)
    needle='    binding.validate().map_err(|_| "invalid realization")?;'
    out[REG]=port.once(out[REG],needle,needle+'\n    verify_token_price(selected,binding)?;')
    out[REG]+='\n'+(HERE.parent/'e/tokens.rs').read_text()
    for (p,part),text in tests(roots).items():
        out[p]+='\n#[cfg(test)]\nmod '+NAME+'_'+part+' {\n'+textwrap.indent(text,'    ')+'\n}\n'
    return out

def changes(roots):
    src=candidate.load(roots)
    out=change(roots)
    for stage,base in [('main',src['main']),('c',src['main']|candidate.patch(src)),
                       ('f',src['main']|turns.change(src))]:
        yield stage,base,{p:t for p,t in out.items() if base.get(p)!=t}

def delta(roots,stage):
    for tag,base,changeset in changes(roots):
        if stage==tag:
            return port.render(base,changeset).encode()
    raise ValueError('base')

def components(roots):
    data=units.linked(roots)
    queue=turns.files(roots)
    for p in ('src/lib.rs','src/queue.rs','src/queue_tests.rs'):
        data[p]=queue[p]
    return data

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in port.REVISIONS:p.add_argument(k,type=Path)
    p.add_argument('--diff',type=Path)
    p.add_argument('--after-c',type=Path)
    p.add_argument('--after-f',type=Path)
    p.add_argument('--script',type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in port.REVISIONS}
    for tag,dest in (('main',a.diff),('c',a.after_c),('f',a.after_f)):
        data=delta(roots,tag)
        print(tag,len(data),sha256(data).hexdigest())
        if dest:
            with dest.open('xb') as out:out.write(data)
    files=components(roots)
    print(len(test_names(roots)),sha256(json.dumps(files,sort_keys=True,separators=(',',':')).encode()).hexdigest())
    if a.script:
        with a.script.open('x') as f:f.write(checks.script(files))
