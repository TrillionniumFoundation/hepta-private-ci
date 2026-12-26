"""Load pinned public inputs locally. No external model or tokenizer code."""
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import subprocess

from robust_use.source import BASE, REV

STUDY = BASE + 'pythia_same_support/'
FILES = {
    'fixture.json': '7111d7138eb062d58a000fc5d49e778d171d60a6c0f28f6c8e272c732e5cbc77',
    'results.json': '2a00eb1251482135351e671ed418447beaa1fdc5047ae294a719d72a14be3b5d',
    'model_receipt.json': 'edac44845d7dd7823d3a3a0af999d939295577d1238d29362480f3f8d2ec95ff',
}
VERSIONS = {'torch': '2.9.1+cpu', 'transformers': '4.57.1', 'safetensors': '0.5.2',
            'tokenizers': '0.22.1', 'huggingface-hub': '0.36.0'}


def read(repo, name):
    data = subprocess.check_output(['git', '--no-lazy-fetch', '-C', str(repo),
                                    'cat-file', 'blob', f'{REV}:{STUDY}{name}'])
    if sha256(data).hexdigest() != FILES[name]:
        raise ValueError('wrong source')
    return json.loads(data)


def verify(directory, repo):
    directory = Path(directory)
    receipt = read(repo, 'model_receipt.json')
    approved = {r['name']: r for r in receipt['files'] if not r['name'].endswith('.bin')}
    if set(p.name for p in directory.iterdir()) != set(approved):
        raise ValueError('use a separate directory containing exactly the five files')
    for name, row in approved.items():
        p = directory/name
        if not p.is_file() or p.is_symlink() or p.stat().st_size != row['bytes']:
            raise ValueError('unexpected model file')
        if sha256(p.read_bytes()).hexdigest() != row['sha256']:
            raise ValueError('model bytes differ')
    prior = read(repo, 'results.json')
    fixture = read(repo, 'fixture.json')
    if len(fixture['tasks']) != 6 or len(prior['records']) != 6:
        raise ValueError('unexpected tasks')
    for r, t in zip(prior['records'], fixture['tasks'], strict=True):
        info = r['candidates']['same_support_bp']['info']
        if (r['id'], info['layer'], info['neuron'], info['allowed_coordinates']) != (
                t['id'], 5, 55, 257):
            raise ValueError('support differs')
    return fixture, prior, receipt


def load(directory, repo):
    data = verify(directory, repo)
    if {p: version(p) for p in VERSIONS} != VERSIONS:
        raise ValueError('use the locked versions')
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.manual_seed(20261225)
    kw = {'local_files_only': True, 'trust_remote_code': False}
    tok = AutoTokenizer.from_pretrained(directory, **kw)
    net = AutoModelForCausalLM.from_pretrained(
        directory, dtype=torch.float32, use_safetensors=True, **kw).eval()
    net.requires_grad_(False)
    return net, tok, *data
