"""Strict outer projection for the three native state timestamp callers."""
import hashlib
import json
from pathlib import Path
import stat
import subprocess

from datetime_calendar_oracle.custody import require
from state_platform_sources import inverse as platform_inverse

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = "4958aab8cc56b67a163707256e6284dce9df7071"
LIB = "codex-rs/state/src/lib.rs"
METADATA = "codex-rs/state/src/model/thread_metadata.rs"
MODULE = '#[cfg(feature = "hia-native")]\n#[path = "../../../hia/datetime_timestamp.rs"]\nmod hia_datetime_timestamp;\n'
ORIGINALS = {'datetime_to_epoch_millis': 'pub(crate) fn datetime_to_epoch_millis(dt: DateTime<Utc>) -> i64 {\n    dt.timestamp_millis()\n}\n', 'epoch_millis_to_datetime': 'pub(crate) fn epoch_millis_to_datetime(value: i64) -> Result<DateTime<Utc>> {\n    // Values older than 2020 if interpreted as milliseconds are legacy second-precision rows.\n    // Convert them in memory so old state DBs keep ordering correctly after new writes use ms.\n    const MIN_EPOCH_MILLIS: i64 = 1_577_836_800_000;\n    let millis = if value < MIN_EPOCH_MILLIS {\n        value.saturating_mul(1000)\n    } else {\n        value\n    };\n    DateTime::<Utc>::from_timestamp_millis(millis)\n        .ok_or_else(|| anyhow::anyhow!("invalid unix timestamp millis: {value}"))\n}\n', 'epoch_seconds_to_datetime': 'pub(crate) fn epoch_seconds_to_datetime(value: i64) -> Result<DateTime<Utc>> {\n    DateTime::<Utc>::from_timestamp(value, 0)\n        .ok_or_else(|| anyhow::anyhow!("invalid unix timestamp seconds: {value}"))\n}\n'}
CURRENT_SHA256 = {'datetime_to_epoch_millis': 'bd25039a101ce996adc21eac156f6535e656e939423bbcb512c1a19d6490b8fe', 'epoch_millis_to_datetime': '1cf09cb0450c5e3575c3dc82e6b7fb954a21bdc8051185ac66084f1e181191a8', 'epoch_seconds_to_datetime': '851f76c4d1b2dbef18e66eb556fffda2e45c6e3778a11e2fb2fe32d73071072c'}

def function(text, name):
    prefix = 'pub(crate) fn ' + name + '('
    require(text.count(prefix) == 1, 'missing or repeated state timestamp function: ' + name)
    start = text.index(prefix)
    finish = text.index('\n}\n', start) + 3
    return text[start:finish]


def inverse(path, text):
    text = platform_inverse(path, text)
    if path == LIB:
        require(text.count(MODULE) == 1, 'state timestamp module differs')
        return text.replace(MODULE, '', 1)
    if path == METADATA:
        for name, original in ORIGINALS.items():
            current = function(text, name)
            require(hashlib.sha256(current.encode()).hexdigest() == CURRENT_SHA256[name],
                    'state timestamp caller differs: ' + name)
            text = text.replace(current, original, 1)
    return text


def source_custody(original_repo):
    raw = subprocess.check_output(['git', '-C', str(original_repo), 'ls-tree', '-rz', REFERENCE,
                                   '--', 'codex-rs/state/src', 'codex-rs/state/tests'])
    entries = {}
    for entry in raw.split(b'\0'):
        if not entry:
            continue
        header, name = entry.split(b'\t', 1)
        if not name.endswith(b'.rs'):
            continue
        mode, kind, blob = header.decode().split()
        require(mode == '100644' and kind == 'blob', 'unexpected original state source kind')
        entries[name.decode()] = blob
    current = {str(path.relative_to(ROOT)) for directory in ('src', 'tests')
               for path in (ROOT / 'codex-rs/state' / directory).rglob('*.rs')}
    require(current == set(entries), 'complete state source inventory changed')
    inventory = []
    for path, blob in sorted(entries.items()):
        data = (ROOT / path).read_bytes()
        admitted_current = platform_inverse(path, data.decode()).encode()
        original = inverse(path, data.decode()).encode()
        actual = hashlib.sha1(b'blob ' + str(len(original)).encode() + b'\0' + original).hexdigest()
        require(actual == blob, 'original state source changed: ' + path)
        inventory.append({'path': path, 'original_git_blob': blob,
                          'original_bytes': len(original), 'original_sha256': hashlib.sha256(original).hexdigest(),
                          'current_bytes': len(admitted_current), 'current_sha256': hashlib.sha256(admitted_current).hexdigest()})
    return inventory


def generate():
    current = (ROOT / METADATA).read_text()
    modules = []
    for label in ('original', 'current'):
        bodies = [ORIGINALS[name] if label == 'original' else function(current, name)
                  for name in ORIGINALS]
        modules.append('mod ' + label + ' {\nuse anyhow::Result;\nuse chrono::{DateTime, Utc};\n'
                       + '\n'.join(bodies) + '\n}\n')
    return '\n'.join(modules)


def physical_inventory():
    """Bind the actual files separately from the older retention projection."""
    result = []
    for directory in ('src', 'tests'):
        for path in sorted((ROOT / 'codex-rs/state' / directory).rglob('*.rs')):
            metadata = path.lstat()
            require(stat.S_ISREG(metadata.st_mode) and not path.is_symlink(),
                    'state source is not a regular file: ' + str(path))
            data = path.read_bytes()
            result.append({'path': str(path.relative_to(ROOT)),
                           'mode': stat.S_IMODE(metadata.st_mode),
                           'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
    return sorted(result, key=lambda row: row['path'])
