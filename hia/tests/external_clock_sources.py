"""Bind complete original app-server sources and extract actual clock fragments."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile

from datetime_calendar_oracle.custody import require
from external_clock_platform_sources import PATHS as PLATFORM_PATHS, history as platform_history, identity as platform_identity, project as platform_project

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = "756f7a31ad4373809a00da65a91ba1ca4571f6cb"
CLOCK = "codex-rs/app-server/src/current_time.rs"
PROTOCOL = "codex-rs/app-server-protocol/src/protocol/v2/current_time.rs"
CATALOG_PARENT = "codex-rs/app-server/tests/suite/v2/plugin_list.rs"
CATALOG_TESTS = "codex-rs/app-server/tests/suite/v2/plugin_list_tests.rs"
CATALOG_PARENT_SHA256 = "246df87390d2db1d84cbfd8bc814f2b2f00e498c02c1186ee3762d44f07e877b"
CATALOG_TESTS_SHA256 = "01020b03ecd707c1e64c647c7541d40d032233c924ebe6997e1489b45e21f099"
CATALOG_SPLIT_TESTS_SHA256 = "7c405472e4bc974033e035a317a8a1803e49897f8036693ac2b27bd94af9f204"
CATALOG_MODULE = b'#[cfg(test)]\n#[path = "plugin_list_tests.rs"]\nmod plugin_list_tests;\n\n'
CATALOG_SPLIT_TEST_PREFIX = b'use super::*;\n\n'
CATALOG_TEST_PREFIX = b'use anyhow::Result;\nuse chrono::Utc;\nuse pretty_assertions::assert_eq;\n\nuse super::cached_remote_catalog_plugin_ids;\nuse super::rewrite_cached_remote_catalog_fetched_at;\n\n'
MODULE = '''#[cfg(feature = "hia-native")]
#[path = "../../../hia/external_clock.rs"]
mod hia_external_clock;

'''
NATIVE_DEADLINE = '''            #[cfg(feature = "hia-native")]
            let wake_at = hia_external_clock::deadline(
                started_at.timestamp(),
                started_at.timestamp_subsec_nanos(),
                duration,
            )
            .context("external sleep duration is outside the supported range")?
            .map(|(seconds, nanos)| {
                DateTime::from_timestamp(seconds, nanos)
                    .context("native external sleep deadline is not a valid UTC timestamp")
            })
            .transpose()?
            .context("external sleep deadline is outside the supported range")?;
'''
NATIVE_RESPONSE = '''    #[cfg(feature = "hia-native")]
    {
        hia_external_clock::response(response.current_time_at)
            .map(|(seconds, nanos)| {
                DateTime::from_timestamp(seconds, nanos)
                    .context("native current-time response is not a valid UTC timestamp")
            })
            .transpose()?
            .ok_or_else(|| anyhow!("current-time response is outside the supported range"))
    }
'''
DEFAULT_RESPONSE = '''    #[cfg(not(feature = "hia-native"))]
    {
        DateTime::from_timestamp(response.current_time_at, 0)
            .ok_or_else(|| anyhow!("current-time response is outside the supported range"))
    }
'''
ORIGINAL_RESPONSE = '''    DateTime::from_timestamp(response.current_time_at, 0)
        .ok_or_else(|| anyhow!("current-time response is outside the supported range"))
'''


def replace_once(text, before, after=""):
    require(text.count(before) == 1, "clock source fragment missing or repeated")
    return text.replace(before, after, 1)


def inverse(path, text):
    if path != CLOCK:
        return text
    text = replace_once(text, MODULE)
    text = replace_once(text, NATIVE_DEADLINE)
    text = replace_once(text, '            #[cfg(not(feature = "hia-native"))]\n')
    return replace_once(text, NATIVE_RESPONSE + DEFAULT_RESPONSE, ORIGINAL_RESPONSE)


def capture_catalog_tests(root):
    source = root / CATALOG_TESTS
    require(source.is_file() and not source.is_symlink()
            and source.resolve(strict=True) == source.absolute(),
            "catalog helper tests must be a physical regular file")
    a = source.lstat()
    require(stat.S_ISREG(a.st_mode) and a.st_mode & 0o111 == 0,
            "catalog helper test source mode differs")
    data = source.read_bytes()
    b = source.lstat()
    fields = ("st_dev", "st_ino", "st_mode", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")
    require(tuple(getattr(a, k) for k in fields) == tuple(getattr(b, k) for k in fields),
            "catalog helper tests changed during capture")
    require(hashlib.sha256(data).hexdigest() == CATALOG_TESTS_SHA256
            and data.startswith(CATALOG_TEST_PREFIX), "catalog helper test source differs")
    return data


def restore_catalog_parent(data, tests):
    require(hashlib.sha256(data).hexdigest() == CATALOG_PARENT_SHA256
            and data.count(CATALOG_MODULE) == 1, "catalog split parent source differs")
    require(hashlib.sha256(tests).hexdigest() == CATALOG_TESTS_SHA256
            and tests.startswith(CATALOG_TEST_PREFIX), "catalog helper test source differs")
    split_tests = CATALOG_SPLIT_TEST_PREFIX + tests[len(CATALOG_TEST_PREFIX):]
    require(hashlib.sha256(split_tests).hexdigest() == CATALOG_SPLIT_TESTS_SHA256,
            "catalog import repair does not reconstruct previous split source")
    restored = data.replace(CATALOG_MODULE, split_tests[len(CATALOG_SPLIT_TEST_PREFIX):] + b'\n', 1)
    require(platform_identity(restored) == platform_history()["files"][CATALOG_PARENT]["after"],
            "catalog split does not reconstruct previous qualified physical source")
    return restored


def source_custody(original_repo, platform_report=None):
    scopes = ['codex-rs/app-server/src', 'codex-rs/app-server/tests']
    raw = subprocess.check_output(['git', '-C', str(original_repo), 'ls-tree', '-rz', REFERENCE, '--', *scopes])
    entries = {}
    for record in raw.split(b'\0'):
        if not record:
            continue
        header, name = record.split(b'\t', 1)
        if name.endswith(b'.rs'):
            mode, kind, blob = header.decode().split()
            require(mode == '100644' and kind == 'blob', "original app-server source mode differs")
            entries[name.decode()] = blob
    current = {str(path.relative_to(ROOT)) for scope in scopes for path in (ROOT / scope).rglob('*.rs')}
    require(CATALOG_TESTS not in entries and current == set(entries) | {CATALOG_TESTS},
            "complete original app-server Rust inventory differs")
    catalog_tests = capture_catalog_tests(ROOT)
    if platform_report is not None:
        platform_report.append({'path': CATALOG_TESTS, 'physical': platform_identity(catalog_tests),
                                'kind': 'exact_additional_catalog_helper_tests'})
    inventory, sources = [], {}
    for path, blob in sorted(entries.items()):
        source = ROOT / path
        require(source.is_file() and not source.is_symlink() and source.stat().st_mode & 0o111 == 0,
                'original app-server source is not a regular non-executable file: ' + path)
        physical = source.read_bytes()
        data = restore_catalog_parent(physical, catalog_tests) if path == CATALOG_PARENT else physical
        data, platform = platform_project(path, data)
        if path == CATALOG_PARENT:
            require(platform is not None, "catalog source history missing")
            platform = {**platform, 'previous_physical': platform['physical'],
                        'physical': platform_identity(physical),
                        'catalog_helper_tests': platform_identity(catalog_tests)}
        if platform is not None and platform_report is not None:
            platform_report.append(platform)
        original = inverse(path, data.decode()).encode()
        require(hashlib.sha1(f'blob {len(original)}\0'.encode() + original).hexdigest() == blob,
                'complete original app-server projection differs: ' + path)
        inventory.append({'path': path, 'original_git_blob': blob,
                          'original': {'bytes': len(original), 'sha256': hashlib.sha256(original).hexdigest()},
                          'current': {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}})
        if path == CLOCK:
            sources = {'original': original.decode(), 'current': data.decode()}
    protocol = (ROOT / PROTOCOL).read_bytes()
    require(protocol == subprocess.check_output(['git', '-C', str(original_repo), 'show', REFERENCE + ':' + PROTOCOL]),
            "original external-clock protocol changed")
    return inventory, sources, protocol.decode()


def generate(sources, protocol):
    structs = re.findall(r'^pub struct CurrentTimeReadResponse \{\n.*?^\}\n', protocol, re.M | re.S)
    require(len(structs) == 1, "original time response type differs")
    response_type = replace_once(structs[0], '    #[ts(type = "number")]\n')
    require(re.findall(r'^    pub (.*),$', response_type, re.M) == ['current_time_at: i64'],
            "response observation must retain its complete original scalar field")
    generated, fragments = [response_type], []
    for label, text in sources.items():
        sleep = text.index('    fn sleep(')
        start = text.index('            #[cfg(feature = "hia-native")]\n' if label == 'current'
                           else '            let wake_at = started_at\n', sleep)
        deadline = text[start:text.index('\n            loop {', start)]
        start = text.index('    #[cfg(feature = "hia-native")]\n' if label == 'current'
                           else '    DateTime::from_timestamp(response.current_time_at, 0)\n',
                           text.index('    let response: CurrentTimeReadResponse ='))
        response = text[start:text.index('\n}\n\nfn require_single_current_time_connection', start)] + '\n'
        for name, fragment in [('deadline', deadline), ('response', response)]:
            fragments.append({'kind': label, 'name': name, 'bytes': len(fragment.encode()),
                              'sha256': hashlib.sha256(fragment.encode()).hexdigest()})
        generated.append('mod ' + label + ' {\nuse super::*;\n')
        generated.append('pub fn deadline(started_at: DateTime<Utc>, duration: Duration) -> Result<DateTime<Utc>> {\n'
                         + deadline + 'Ok(wake_at)\n}\n')
        generated.append('pub fn response(response: CurrentTimeReadResponse) -> Result<DateTime<Utc>> {\n'
                         + response + '}\n}\n')
    return ''.join(generated), fragments


def inventory_sha256(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def source_controls(original_repo):
    """Exercise the complete source guard using isolated, actual source copies."""
    global ROOT
    producer = ROOT
    inventory, _, _ = source_custody(original_repo)
    results = [{'name': 'complete_unmodified_projection', 'passed': True}]
    with tempfile.TemporaryDirectory(prefix='codex-external-clock-source-controls-') as directory:
        root = Path(directory).resolve()
        for name in [row['path'] for row in inventory] + [PROTOCOL, CATALOG_TESTS]:
            destination = root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(producer / name, destination)
        try:
            ROOT = root
            require(source_custody(original_repo)[0] == inventory, "isolated source projection differs")
            clock = (root / CLOCK).read_bytes()
            unrelated = next(row['path'] for row in inventory if row['path'] != CLOCK)
            test = next(row['path'] for row in inventory if row['path'].startswith('codex-rs/app-server/tests/'))
            changes = [
                ('native_branch_missing', CLOCK, clock.replace(NATIVE_DEADLINE.encode(), b'', 1)),
                ('native_branch_repeated', CLOCK, clock.replace(NATIVE_DEADLINE.encode(), NATIVE_DEADLINE.encode() * 2, 1)),
                ('module_missing', CLOCK, clock.replace(MODULE.encode(), b'', 1)),
                ('original_poll_loop_changed', CLOCK, clock.replace(b'            loop {', b'            loop { /* changed */', 1)),
                ('unrelated_source_changed', unrelated, (root / unrelated).read_bytes() + b'\n// changed\n'),
                ('original_test_missing', test, None),
                ('new_unlisted_source', 'codex-rs/app-server/src/external_clock_unlisted.rs', b'// unlisted\n'),
                ('catalog_helper_tests_missing', CATALOG_TESTS, None),
                ('catalog_helper_tests_byte_drift', CATALOG_TESTS, (root / CATALOG_TESTS).read_bytes() + b'\n'),
                ('protocol_scalar_changed', PROTOCOL, (root / PROTOCOL).read_bytes().replace(b'current_time_at: i64', b'current_time_at: u64', 1)),
            ]
            for relative in sorted(PLATFORM_PATHS):
                after = (root / relative).read_bytes()
                before = platform_history()['files'][relative]['before_text'].encode()
                changes.extend([('platform_byte_drift_' + Path(relative).name, relative, after + b'\n'),
                                ('platform_historical_input_' + Path(relative).name, relative, before)])
            for name, relative, changed in changes:
                path = root / relative
                old = path.read_bytes() if path.exists() else None
                require(old != changed, "source control did not change its input")
                try:
                    if changed is None:
                        path.unlink()
                    else:
                        path.write_bytes(changed)
                    try:
                        source_custody(original_repo)
                    except ValueError as error:
                        results.append({'name': name, 'passed': True, 'rejection': str(error),
                                        'changed_path': relative, 'changed_sha256': None if changed is None
                                        else hashlib.sha256(changed).hexdigest()})
                    else:
                        raise AssertionError('source guard accepted ' + name)
                finally:
                    if old is None:
                        path.unlink()
                    else:
                        path.write_bytes(old)
            require(source_custody(original_repo)[0] == inventory, "restored source controls differ")
        finally:
            ROOT = producer
    require(source_custody(original_repo)[0] == inventory, "source controls modified the producer")
    return {'passed': True, 'complete_source_files': len(inventory), 'controls': results}
