"""Bind full original login/memory sources and retain their actual calculations."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

from datetime_calendar_oracle.custody import require

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = "756f7a31ad4373809a00da65a91ba1ca4571f6cb"
LOGIN = "codex-rs/login/src/lib.rs"
AUTH = "codex-rs/login/src/auth/manager.rs"
MEMORY = "codex-rs/memories/write/src/lib.rs"
PRUNE = "codex-rs/memories/write/src/extensions/prune.rs"


def replace_once(text, before, after=""):
    require(text.count(before) == 1, "source fragment missing or repeated")
    return text.replace(before, after, 1)


def inverse(path, text):
    if path in (LOGIN, MEMORY):
        relative = "../../../" if path == LOGIN else "../../../../"
        return replace_once(text, '#[cfg(feature = "hia-native")]\n'
                            f'#[path = "{relative}hia/datetime_offset.rs"]\n'
                            'mod hia_datetime_offset;\n\n')
    if path == AUTH:
        text, count = re.subn(r'^            #\[cfg\(feature = "hia-native"\)\]\n'
                             r'            \{\n.*?^            \}\n', '', text, flags=re.M | re.S)
        require(count == 1, "token native branch differs")
        text = replace_once(text, '            #[cfg(not(feature = "hia-native"))]\n')
        text, count = re.subn(r'^        #\[cfg\(feature = "hia-native"\)\]\n'
                             r'        \{\n.*?^        \}\n', '', text, flags=re.M | re.S)
        require(count == 1, "fallback native branch differs")
        return replace_once(text, '        #[cfg(not(feature = "hia-native"))]\n'
                            '        {\n'
                            '            last_refresh < Utc::now() - chrono::Duration::days(TOKEN_REFRESH_INTERVAL)\n'
                            '        }',
                            '        last_refresh < Utc::now() - chrono::Duration::days(TOKEN_REFRESH_INTERVAL)')
    if path == PRUNE:
        text, count = re.subn(r'^    #\[cfg\(feature = "hia-native"\)\]\n'
                             r'    let cutoff = .*?^    \}\);\n', '', text, flags=re.M | re.S)
        require(count == 1, "prune native calculation differs")
        text = replace_once(text, '#[cfg(not(feature = "hia-native"))]\nuse chrono::Duration;\n',
                            'use chrono::Duration;\n')
        return replace_once(text, '    #[cfg(not(feature = "hia-native"))]\n')
    return text


def source_custody(original_repo):
    scopes = [f'{owner}/{directory}' for owner in ('codex-rs/login', 'codex-rs/memories/write')
              for directory in ('src', 'tests')]
    raw = subprocess.check_output(['git', '-C', str(original_repo), 'ls-tree', '-rz', REFERENCE, '--', *scopes])
    entries = {}
    for record in raw.split(b'\0'):
        if not record:
            continue
        header, name = record.split(b'\t', 1)
        if name.endswith(b'.rs'):
            mode, kind, blob = header.decode().split()
            require(mode == '100644' and kind == 'blob', "original source mode differs")
            entries[name.decode()] = blob
    current = {str(path.relative_to(ROOT)) for scope in scopes for path in (ROOT / scope).rglob('*.rs')}
    require(current == set(entries), "complete original login/memory source inventory differs")
    originals, currents, inventory = {}, {}, []
    for path, blob in sorted(entries.items()):
        data = (ROOT / path).read_bytes()
        original = inverse(path, data.decode()).encode()
        require(hashlib.sha1(f'blob {len(original)}\0'.encode() + original).hexdigest() == blob,
                'original source projection differs: ' + path)
        inventory.append({'path': path, 'original_git_blob': blob,
                          'original': {'bytes': len(original), 'sha256': hashlib.sha256(original).hexdigest()},
                          'current': {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}})
        if path in (LOGIN, AUTH, MEMORY, PRUNE):
            originals[path], currents[path] = original.decode(), data.decode()
    return inventory, originals, currents


def calculation(text, method, start, end):
    begin = text.index(start, text.index(method))
    return text[begin:text.index(end, begin)]


def generate(originals, currents):
    memory_constant = re.findall(r'^    pub\(super\) const RETENTION_DAYS: i64 = [^\n]+;\n', originals[MEMORY], re.M)
    require(len(memory_constant) == 1, "fixed original pruning interval differs")
    generated = ['mod extension_resources {\n' + memory_constant[0] + '}\n']
    fragments, original_expressions = [], []
    for label, sources in [('original', originals), ('current', currents)]:
        auth, prune = sources[AUTH], sources[PRUNE]
        constants = re.findall(r'^const (?:TOKEN_REFRESH_INTERVAL|CHATGPT_ACCESS_TOKEN_REFRESH_WINDOW_MINUTES): i64 = [^\n]+;\n', auth, re.M)
        require(len(constants) == 2, "original authentication intervals differ")
        token = calculation(auth, 'fn should_refresh_proactively(',
                            '            #[cfg(feature = "hia-native")]\n' if label == 'current' else '            return expires_at',
                            '        }\n        let last_refresh = match')
        fallback = calculation(auth, '        let last_refresh = match auth_dot_json.last_refresh',
                               '        #[cfg(feature = "hia-native")]\n' if label == 'current' else '        last_refresh < ',
                               '    }\n\n    async fn refresh_external_auth(')
        cleanup = calculation(prune, 'async fn prune_old_extension_resources_with_now(',
                              '    #[cfg(feature = "hia-native")]\n' if label == 'current' else '    let cutoff = ',
                              '    let extensions_root = ')
        comparison = '            if resource_timestamp > cutoff {\n                continue;\n            }\n'
        require(prune.count(comparison) == 1, "original pruning comparison differs")
        if label == 'original':
            original_expressions = [token.split('<= ', 1)[1].strip().removesuffix(';'),
                                    fallback.split('last_refresh < ', 1)[1].strip(),
                                    cleanup.split('let cutoff = ', 1)[1].strip().removesuffix(';')]
        generated.append('mod ' + label + ' {\nuse super::*;\n' + ''.join(constants))
        for name, args, actual, observer in [
            ('token', 'expires_at: DateTime<Utc>', token, token),
            ('fallback', 'last_refresh: DateTime<Utc>', fallback, fallback),
            ('prune', 'now: DateTime<Utc>, resource_timestamp: DateTime<Utc>', cleanup + comparison,
             cleanup + comparison.replace('continue;', 'return false;') + 'true\n'),
        ]:
            fragments.append({'kind': label, 'name': name, 'bytes': len(actual.encode()),
                              'sha256': hashlib.sha256(actual.encode()).hexdigest()})
            generated.append('pub fn ' + name + '(' + args + ') -> bool {\n'
                             + observer.replace('Utc::now()', 'super::read_clock()') + '\n}\n')
        if label == 'original':
            generated.append('pub fn boundary(now: DateTime<Utc>, operation: usize) -> DateTime<Utc> {\nmatch operation {\n')
            for operation, expression in enumerate(original_expressions):
                generated.append(str(operation) + ' => ' + expression.replace('Utc::now()', 'now') + ',\n')
            generated.append('_ => unreachable!(),\n}\n}\n')
        generated.append('}\n')
    return ''.join(generated), fragments


def inventory_sha256(inventory):
    return hashlib.sha256(json.dumps(inventory, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
