"""Bind complete original app-server sources and extract actual clock fragments."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from datetime_calendar_oracle.custody import require
from external_clock_platform_sources import PATHS as PLATFORM_PATHS, history as platform_history, project as platform_project, identity

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = "756f7a31ad4373809a00da65a91ba1ca4571f6cb"
CLOCK = "codex-rs/app-server/src/current_time.rs"
PROTOCOL = "codex-rs/app-server-protocol/src/protocol/v2/current_time.rs"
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


# PR #7674's reviewed lifecycle fixture edits must be reversed exactly, not
# accepted as an arbitrary replacement for an original clock source.
FORK_SOURCE_COMMIT = "0bf3422c22e842225e37c4b02eddc0ca3e00c244"
FORK_PROJECTIONS = {
    "codex-rs/app-server/tests/common/test_app_server.rs": (
        "580a86559855f33d6aba083a8146ad3735c892db",
        "c4f4e1e76bdd0c00cda9b942b4884b1e9acf4e1a",
        (
            ("    /// Reads the next message relevant to lifecycle ordering while retaining global\n    /// skills watcher notifications for later inspection. All other messages,\n    /// including lifecycle notifications, retain their original order.\n    pub async fn read_next_message_except_skills_changed(\n        &mut self,\n    ) -> anyhow::Result<JSONRPCMessage> {\n        self.read_stream_until_message(|message| {\n            !matches!(message, JSONRPCMessage::Notification(notification) if notification.method == \"skills/changed\")\n        })\n        .await\n    }\n\n",
             ""),
        ),
    ),
    "codex-rs/app-server/tests/suite/v2/projects.rs": (
        "d1d3c77026865a132fd35f56490b1ff6bf6eff3d",
        "9b84ee2bf4d02407f5ed7149fc94a60ba1e9ee49",
        (
            ("    let JSONRPCMessage::Response(response) =\n        server.read_next_message_except_skills_changed().await?\n    else {\n        panic!(\"thread/fork must respond before lifecycle notifications\");\n",
             "    let JSONRPCMessage::Response(response) = server.read_next_message().await? else {\n        panic!(\"thread/fork must respond before lifecycle notifications\");\n"),
            ("    let JSONRPCMessage::Response(response) =\n        server.read_next_message_except_skills_changed().await?\n    else {\n        panic!(\"ephemeral thread/fork must respond before lifecycle notifications\");\n",
             "    let JSONRPCMessage::Response(response) = server.read_next_message().await? else {\n        panic!(\"ephemeral thread/fork must respond before lifecycle notifications\");\n"),
        ),
    ),
}


def fork_project(path, data):
    if path not in FORK_PROJECTIONS:
        return data, None
    before, after, edits = FORK_PROJECTIONS[path]
    physical = identity(data)
    require(physical["git_blob"] == after, "unreviewed physical fork source: " + path)
    restored = data.decode()
    for postimage, preimage in edits:
        restored = replace_once(restored, postimage, preimage)
    restored = restored.encode()
    historical = identity(restored)
    require(historical["git_blob"] == before, "fork source inverse identity changed: " + path)
    return restored, {"path": path, "physical": physical, "historical_projection": historical,
                      "source_commit": FORK_SOURCE_COMMIT}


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
    require(current == set(entries), "complete original app-server Rust inventory differs")
    inventory, sources = [], {}
    for path, blob in sorted(entries.items()):
        source = ROOT / path
        require(source.is_file() and not source.is_symlink() and source.stat().st_mode & 0o111 == 0,
                'original app-server source is not a regular non-executable file: ' + path)
        data, platform = platform_project(path, source.read_bytes())
        data, fork = fork_project(path, data)
        if platform_report is not None:
            for projection in (platform, fork):
                if projection is not None:
                    platform_report.append(projection)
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
        root = Path(directory)
        for name in [row['path'] for row in inventory] + [PROTOCOL]:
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
                ('protocol_scalar_changed', PROTOCOL, (root / PROTOCOL).read_bytes().replace(b'current_time_at: i64', b'current_time_at: u64', 1)),
            ]
            for relative in sorted(PLATFORM_PATHS):
                after = (root / relative).read_bytes()
                before = platform_history()['files'][relative]['before_text'].encode()
                changes.extend([('platform_byte_drift_' + Path(relative).name, relative, after + b'\n'),
                                ('platform_historical_input_' + Path(relative).name, relative, before)])
            for relative in sorted(FORK_PROJECTIONS):
                after = (root / relative).read_bytes()
                before, _ = fork_project(relative, after)
                changes.extend([('fork_byte_drift_' + Path(relative).name, relative, after + b'\n'),
                                ('fork_historical_input_' + Path(relative).name, relative, before)])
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
