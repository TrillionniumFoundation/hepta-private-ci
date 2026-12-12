"""Copy pinned repository fixtures and fetch UCI data; refuse differing inputs."""
from pathlib import Path
import base64
import hashlib
import urllib.request

ROOT = Path(__file__).parent
REPOSITORY_FIXTURES = ROOT.resolve().parents[1] / 'codex-rs' / 'hepta-neuron' / 'fixtures'
COMMIT = '494689d10dde0883f9140b9ed6c42f1c97833fac'
GITHUB = f'https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/{COMMIT}/codex-rs/hepta-neuron/fixtures/'
INPUTS = [
    ('hcsn-pen-phase-v1.bin', GITHUB+'hcsn-pen-phase-v1.bin',
     '2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74'),
    ('hcsn-pen-phase-v1-rows.bin', GITHUB+'hcsn-pen-phase-v1-rows.bin',
     '284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10'),
    ('pendigits.zip',
     'https://archive.ics.uci.edu/static/public/81/pen+based+recognition+of+handwritten+digits.zip',
     '1e02bea023613c2b11c9492f6f34caf975420455934f3527d270cee9a1f03b64'),
]


def main():
    for name,url,digest in INPUTS:
        path=ROOT/name
        if path.exists():
            data=path.read_bytes()
        elif name.startswith('hcsn-pen-phase-v1') and (REPOSITORY_FIXTURES/name).is_file():
            data=(REPOSITORY_FIXTURES/name).read_bytes()
        else:
            with urllib.request.urlopen(url,timeout=30) as response:
                data=response.read(2*1024*1024+1)
            if len(data)>2*1024*1024:
                raise ValueError('input exceeds expected bounded size')
        if hashlib.sha256(data).hexdigest()!=digest:
            raise ValueError(f'{name}: source digest mismatch')
        if not path.exists():
            with path.open('xb') as output:output.write(data)
        if name.endswith('-rows.bin'):
            b64=ROOT/'hcsn-pen-phase-v1-rows.base64'
            if b64.exists():
                if base64.b64decode(b64.read_text())!=data:raise ValueError('fixture base64 differs')
            else:
                with b64.open('x') as output:output.write(base64.b64encode(data).decode()+'\n')
        print(name,len(data),digest)


if __name__=='__main__':main()
