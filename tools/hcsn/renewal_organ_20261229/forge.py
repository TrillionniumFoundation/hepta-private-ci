"""Write all F32 tensors with a task readout. No label or dataset access."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from tools.hcsn.direct_stem_20261227 import program
from tools.hcsn.renewal_organ_20261229 import ink

PINS = {
    'program.py': '3561face7e8c69e268644b49630a9be29f78e08be2c00c01da5627823ba7a562',
    'upstream/config.py': '82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e',
    'upstream/model.py': '3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3',
}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pin():
    for name, expected in PINS.items():
        if sha(Path(program.__file__).parent / name) != expected:
            raise ValueError(f"review updated source before regenerating {name}")
    return dict(PINS, ink=sha(Path(ink.__file__)), forge=sha(Path(__file__)))


class Body:
    """Reuse the fixed mathematical body alone. Old coordinate probes are excluded."""
    def __init__(self, preset):
        self.pins = pin()
        self.config = program.config_for(preset)
        self.specs = [s for s in program.tensor_specs(self.config) if not s.name.startswith('heads.')]
        self.basis = program.dct_basis(self.config.width)

    def tensors(self):
        for spec in self.specs:
            a = np.empty(spec.numel, dtype='<f4')
            for offset in range(0, a.size, 1 << 19):
                part = a[offset:offset + (1 << 19)]
                part[:] = program.DirectProgram.fill(self, spec, offset, part.size)
            yield spec.name, a.reshape(spec.shape)
        w, _ = ink.bank()
        inverse = (8. / np.sqrt(self.config.width)) * self.basis[:, :32].T
        yield 'ink.weight', (w.transpose(1, 0, 2) @ inverse).astype('<f4')


def build(root, preset):
    out = Path(root) / preset
    out.mkdir(parents=True, exist_ok=False)
    body = Body(preset)
    receipts = {}
    for name, a in body.tensors():
        if not np.isfinite(a).all():
            raise ValueError(name)
        path = out / (name + '.npy')
        np.save(path, a, allow_pickle=False)
        b = np.load(path, mmap_mode='r', allow_pickle=False)
        if b.dtype != a.dtype or not np.array_equal(a, b):
            raise IOError(name)
        receipts[name] = dict(shape=list(a.shape), sha256=sha(path), count=a.size,
                              nonzero=int(np.count_nonzero(a)), bytes=path.stat().st_size)
    data = dict(preset=preset, source=body.pins, tensors=receipts, device='cpu',
                gradient_steps=0, optimizer_steps=0, fitted_samples=0,
                total={k: sum(r[k] for r in receipts.values()) for k in ('count','nonzero','bytes')})
    (out / 'manifest.json').write_text(json.dumps(data, sort_keys=True, indent=1)+'\n')
    return data['total']


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument('root', type=Path)
    p.add_argument('sizes', nargs='+', choices=program.PRESETS)
    args = p.parse_args()
    for size in args.sizes:
        print(size, build(args.root, size), flush=True)
