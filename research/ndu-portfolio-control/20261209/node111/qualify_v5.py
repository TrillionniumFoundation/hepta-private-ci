"""Replay the captured 32-coordinate v4 failure, its 31-v4-coordinate control, and first derivatives."""
import dataclasses
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import torch

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def jets(mod, data, keep):
    args = [data[key][keep].clone().requires_grad_() for key in mod.PARAMETERS]
    s = mod.sample_interval(*args, gaussian=data['gaussian'][keep], uniform=data['uniform'][keep])
    g = {}
    for field in ('voltage', 'log_hit_mass'):
        g[field] = torch.autograd.grad(getattr(s, field).sum(), args, retain_graph=True)
    return s, g

def main(raw_path, clean, patched, out):
    assert sys.dont_write_bytecode
    assert digest(raw_path) == 'e69d0fb85497f1b8589065bea21a9d6b95b6692f7fdabd8383ac79820f1edc35'
    assert digest(patched) == 'a6a0e52efee1692cdc0beb598d71160f237ee00421cbfa730695847c2c9f6672'
    torch.set_num_threads(1)
    sys.path.insert(0, str(clean))
    from experiments.multimodal_output_portfolio.joint_hepta_20261029 import sampled_hepta_torch_logmass_v4 as v4
    assert digest(Path(v4.__file__)) == '2c66c672ca9713374d89b55c4035adb8fc5a465038c7ea14cc427a02be99fbc6'
    name = v4.__package__ + '.sampled_hepta_torch_logmass_v5'
    spec = importlib.util.spec_from_file_location(name, patched)
    v5 = importlib.util.module_from_spec(spec)
    sys.modules[name] = v5
    spec.loader.exec_module(v5)
    contexts = json.loads(raw_path.read_bytes())['contexts']
    source = contexts[1]['tensors']
    data = {key: torch.tensor([float.fromhex(y) for y in source[key]['values']], dtype=torch.float64)
            for key in (*v4.PARAMETERS, 'gaussian', 'uniform')}
    bad = torch.tensor(contexts[0]['tensors']['invalid']['values'])
    assert bad.nonzero().flatten().tolist() == [27]
    all_rows = torch.ones_like(bad)
    try:
        jets(v4, data, all_rows)
    except FloatingPointError as e:
        assert 'First-passage probabilities' in str(e)
    else:
        raise AssertionError('Original experiment no longer reproduces')
    old, old_grad = jets(v4, data, ~bad)
    new, new_grad = jets(v5, data, all_rows)
    # Compare IEEE-754 payloads, including signed zero.
    audit = {}
    for f in dataclasses.fields(new):
        if f.name == 'profile':
            continue
        a, b = getattr(old, f.name), getattr(new, f.name)[~bad]
        assert a.contiguous().view(torch.uint8).equal(b.contiguous().view(torch.uint8)), f.name
        audit[f.name] = int(a.numel())
    grad_audit = {}
    for f in old_grad:
        for key, a, b in zip(v5.PARAMETERS, old_grad[f], new_grad[f], strict=True):
            assert a.contiguous().view(torch.uint8).equal(b[~bad].contiguous().view(torch.uint8)), (f, key)
            grad_audit[f + '/' + key] = a.numel()
    assert not bool(new.hit[27])
    assert float(new.survival_probability[27]).hex() == '0x1.fffffffffffffp-1'
    result = {'profile':new.profile, 'capture_sha256':digest(raw_path), 'updated_source_sha256':digest(patched),
              'original_source_sha256':digest(Path(v4.__file__)), 'preserved_coordinates':31,
              'forward_bit_patterns_checked':audit, 'derivative_bit_patterns_checked':grad_audit, 'repaired_coordinate':27,
              'values_hex':{f:float(getattr(new, f)[27].detach()).hex() for f in ('voltage','log_hit_mass','survival_probability','hit_probability')},
              'derivatives_hex':{f:{k:float(a[27]).hex() for k,a in zip(v5.PARAMETERS,g,strict=True)} for f,g in new_grad.items()}}
    with out.open('x') as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write('\n')
    print(json.dumps(result))
if __name__ == '__main__':
    main(*(Path(s) for s in sys.argv[1:]))
