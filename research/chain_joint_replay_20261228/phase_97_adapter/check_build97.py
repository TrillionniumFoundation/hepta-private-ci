"""Local receipt verification. --full reads the two original developer directories."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess

HERE = Path(__file__).resolve().parent
COMMIT = '878b8f9bbdd03b642ff9745283126232fa83210e'
TREE = 'e8c27b7b1dc739044b3caece4ee346994e826513'
FIXTURE = '660e56ddb933c9a30740599d86ea932d07dc6f5e'
CARGO_LOGS = {
    'build97.log': 'cfea1f5f7e460a7882ca5e719c696f45358f103132949b3d878787bb50b84c55',
    'build97.jsonl': '8254c26caea6299866827d1507a7f8c7b17520061edd52ddf3ecc44d63b21341',
    'build97b.log': '7269bca147ca449ecb0176314e1f2a093865ac0c5ce41f1e9f94f55fce991ec9',
    'build97b.jsonl': 'ba13a4dc04be97e890629a48cda2cad6eb5fd8db1936bfe1f961f27dd36e1699',
}
PACKAGES = ('trnm_protocol','trnm_crypto_primitives','trnm_release_bundle','trnm_pon_node','trnm-pon-node')
FEATURES = ['default', 'pq-native-openssl']


def need(ok, message):
    if not ok:
        raise ValueError(message)


def pin(p):
    data = p.read_bytes()
    return dict(sha256=hashlib.sha256(data).hexdigest(), size=len(data))


def inspect(root):
    src = root/'src878'
    env = dict(os.environ, GIT_NO_LAZY_FETCH='1', GIT_OPTIONAL_LOCKS='0',
               GIT_ALLOW_PROTOCOL='file', GIT_NO_REPLACE_OBJECTS='1', GIT_TERMINAL_PROMPT='0')
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=src, env=env).strip().decode()

    need(git('rev-parse','HEAD') == COMMIT and git('rev-parse','HEAD^{tree}') == TREE, 'source')
    need(not git('status','--porcelain=v1'), 'working copy')
    build = json.loads((root/'built.json').read_bytes())
    need(build['tree'] == TREE and build['source'] == COMMIT and build['production'] is False and
         build['fixture_source'] == FIXTURE and build['features'] == FEATURES, 'scope')
    need(build['cargo'].startswith('cargo 1.95.0 ') and build['rustc'].startswith('rustc 1.95.0 '), 'toolchain')
    target = root/'build/debug'
    for key, path in dict(cli=target/'trnm-pon-node', helper=root/'open97', helper_source=root/'open97.rs',
                          manifest=root/'fixture/manifest.json', lock=src/'trillionnium/Cargo.lock').items():
        need(build[key] == pin(path), 'artifact')
    for name, digest in CARGO_LOGS.items():
        need(pin(root/name)['sha256'] == digest, 'original attempt input')
    rows = [[json.loads(x) for x in (root/f).read_bytes().splitlines()]
            for f in ('build97.jsonl', 'build97b.jsonl')]
    need(not any(x['reason']=='build-finished' for x in rows[0]), 'incomplete first attempt')
    need(rows[1][-1] == dict(reason='build-finished',success=True), 'completed build')
    items = [x for x in rows[1] if x['reason']=='compiler-artifact']
    info = {}
    for name in PACKAGES:
        selected = [x for x in items if x['target']['name'] == name]
        need(len(selected)==1, 'unique Cargo target')
        rec = selected[0]
        need(Path(rec['manifest_path']).resolve().is_relative_to(src.resolve()), 'local manifest')
        if name in ('trnm-pon-node','trnm_pon_node'):
            need(sorted(rec['features']) == FEATURES, 'node feature identity')
        if name == 'trnm-pon-node':
            need(rec['executable'] == str(target/'trnm-pon-node'), 'published file')
        info[name] = dict(features=rec['features'],fresh=rec['fresh'],target=rec['target']['kind'])
    need(len(build['libraries'])==4,'library count')
    for name, digest in build['libraries'].items():
        need(Path(name).name==name and name.endswith('.rlib'),'library path')
        path = target/'deps'/name
        need(pin(path)==digest and sum(str(path) in x['filenames'] for x in items)==1,'helper library')
    old = root.parent.parent/'step83/exchange/runs/native83group'
    paired = paired_bytes(root, old)
    return dict(schema='development-receiver-build-v1', source=COMMIT, tree=TREE, fixture_source=FIXTURE,
                selected_targets=info, cargo_logs=CARGO_LOGS, first_has_build_finished=False,
                second_build_success=True, cargo_json_rows=[len(a) for a in rows],
                artifacts=build, paired=paired, production=False)


def paired_bytes(root, old=None):
    pairs = [f'prime/init-{i}.json' for i in range(4)] + [f'normal/task-{i}.json' for i in range(7)]
    pairs += ['normal/after-prefix.json','normal/after-task.json']
    total = 0
    values = {}
    for rel in pairs:
        p = root/'runs/cli_only_97'/rel
        if old:
            need(p.read_bytes() == (old/rel).read_bytes(), 'frozen CLI output bytes')
        values[rel] = pin(p)
        total += values[rel]['size']
    need(total == 23659 and len(values)==13, 'paired denominator')
    return dict(count=len(values), bytes=total, receipts=values)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true')
    args = parser.parse_args()
    if args.full:
        summary = inspect(HERE)
    else:
        summary = json.loads((HERE/'build-verified97.json').read_bytes())
    need(summary['artifacts'] == json.loads((HERE/'built.json').read_bytes()),'build record')
    need(pin(HERE/'built.json')['sha256'] == '9f9f1ab2572ef9f69770b99edcb9f385ee0c112cdf0c609f795992a54d6926be','build pin')
    need(summary['paired'] == paired_bytes(HERE),'current output fingerprints')
    need(summary['cargo_logs']==CARGO_LOGS and summary['first_has_build_finished'] is False and
         summary['second_build_success'] is True and summary['source']==COMMIT and summary['tree']==TREE
         and summary['fixture_source']==FIXTURE and summary['production'] is False,'identity')
    need(set(summary['selected_targets']) == set(PACKAGES),'expected targets')
    for name in ('trnm_pon_node','trnm-pon-node'):
        need(summary['selected_targets'][name]['features'] == FEATURES,'features')
    print(json.dumps(summary, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
