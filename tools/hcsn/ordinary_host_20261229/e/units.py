"""Isolate one V1 unit ambiguity. Do not change or re-score the signed policy."""
from pathlib import Path
from hashlib import sha256
import sys
import json
import argparse
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'c'))
import checks
import candidate
import port

def experiment(roots):
    data=checks.files(roots)
    data['src/registered.rs']+='\n'+(HERE/'tokens.rs').read_text()
    data['src/registered_tests.rs']+='\n'+(HERE/'tests.rs').read_text()
    return data

def linked(roots):
    files=experiment(roots)
    # Integrate the exact one-line gate and helper without changing V1 optimizer.
    key='src/registered.rs'
    needle='    binding.validate().map_err(|_| "invalid realization")?;'
    files[key]=port.once(files[key],needle,needle+'\n    verify_token_price(selected,binding)?;')
    tests='src/registered_tests.rs'
    files[tests]=port.once(files[tests],
          'assert!(verify_delivery(&q,&i,&d,hash("snapshot"),20).is_ok());',
          'assert!(verify_delivery(&q,&i,&d,hash("snapshot"),20).is_err());')
    return files

def change(roots):
    key=port.A+'prompt_runtime_registry.rs'
    src=candidate.patch(candidate.load(roots))
    original=src[key]
    needle='    binding.validate().map_err(|_| "invalid realization")?;'
    changed=port.once(original,needle,needle+'\n    verify_token_price(selected,binding)?;')
    return port.render(src,{key:changed+'\n'+(HERE/'tokens.rs').read_text()}).encode()

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in port.REVISIONS:p.add_argument(k,type=Path)
    p.add_argument('--script',type=Path)
    p.add_argument('--linked-script',type=Path)
    p.add_argument('--experimental-token-prices',type=Path)
    a=p.parse_args()
    roots={k:getattr(a,k) for k in port.REVISIONS}
    files=experiment(roots)
    sig=sha256(json.dumps(files,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    delta=change(roots)
    if a.script:
        with a.script.open('x') as f:f.write(checks.script(files))
    if a.experimental_token_prices:
        with a.experimental_token_prices.open('xb') as f:f.write(delta)
    strict=linked(roots)
    if a.linked_script:
        with a.linked_script.open('x') as f:f.write(checks.script(strict))
    lsig=sha256(json.dumps(strict,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    print(sig,sha256(delta).hexdigest(),lsig)
