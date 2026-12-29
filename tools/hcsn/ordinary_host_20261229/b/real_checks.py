"""Exercise the pinned Prompt V2 validators and the selected text components in isolation."""
from pathlib import Path
from hashlib import sha256
import argparse
import base64
import bz2
import json
import increment
import offline
import port
HERE=Path(__file__).resolve().parent


def inputs(main):
    data=offline.pinned(main,HERE.parent,True)
    raw=(HERE/'additional.json').read_bytes()
    assert sha256(raw).hexdigest()==increment.EXTRA
    pins=json.loads(raw)['main']
    def part(name):
        p='codex-rs/hepta-prompt-registry/src/'+name+'.rs'
        b=(main/p).read_bytes()
        assert port.blob(b)==pins[p]
        return b.decode()
    v2,delivery=part('v2'),part('delivery')
    logic=(HERE/'registered.rs').read_text()
    component=(
        v2[v2.index('use std::error::'):v2.index('#[cfg(test)]')]+
        v2[v2.index('const BINDING_DOMAIN'):v2.index('#[derive(Clone, Debug, Eq, PartialEq)]\npub struct PromptModelTupleV2')]+
        v2[v2.index('#[derive(Clone, Debug, Eq, PartialEq)]\npub enum PromptRegistryV2Error'):v2.index('pub(crate) fn same_profile')]+
        v2[v2.index('fn ensure_digest'):v2.rindex('#[cfg(test)]')]+
        delivery[delivery.index('pub const MAX_REALIZATION_PAYLOAD_BYTES'):delivery.index('impl PromptRegistry {')]+
        'use codex_hepta_context_compiler::{ContextItem,ContextRole};\nuse codex_hepta_prompt_optimizer::PromptCandidate;\n'+
        logic[logic.index('fn verify_item('):logic.index('fn current_ms()')]+
        '#[cfg(test)]\n#[path="registered_tests.rs"]\nmod checks;\n')
    data['src/registered.rs']=component
    data['src/registered_tests.rs']=(HERE/'registered_tests.rs').read_text()
    return data


def script(data):
    src=(HERE.parent/'offline.py').read_text().split("if __name__==")[0]
    src=port.once(src,'mod selected_request;', 'mod selected_request; mod registered;')
    packed=base64.b64encode(bz2.compress(json.dumps(data).encode())).decode()
    return src+'\nexecute(json.loads(bz2.decompress(base64.b64decode("'+packed+'"))))\n'


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('main',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    s=script(inputs(args.main))
    compile(s,'component','exec')
    with args.output.open('x') as f:
        f.write(s)
