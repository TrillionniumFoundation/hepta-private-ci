"""Compile the source-bound original Rust equality/eligibility decision.

The decision block and eligible function are copied without editing. The
standalone harness projects unrelated database fields out of the owner types;
the original enum/record declarations and derived equality remain in use.
This leaf oracle does not qualify SQLite ownership or replace owner tests.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import shutil

FIXTURES = Path(__file__).resolve().parent / 'fixtures/cognitive_revalidation'


def require(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def declaration(source, marker):
    at = source.index(marker)
    end = source.index('{', at) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[at:end]


HARNESS = r'''
struct Reader<'a> { raw: &'a [u8], at: usize }
impl Reader<'_> {
    fn word(&mut self) -> u64 {
        let word = u64::from_le_bytes(self.raw[self.at..self.at + 8].try_into().unwrap());
        self.at += 8;
        word
    }
    fn text(&mut self) -> String {
        let count = usize::try_from(self.word()).unwrap();
        let text = String::from_utf8(self.raw[self.at..self.at + count].to_vec()).unwrap();
        self.at += count;
        text
    }
    fn signed(&mut self) -> i64 { self.word() as i64 }
    fn scope(&mut self) -> CognitiveScope {
        let tag = self.word();
        let value = self.text();
        match tag {
            0 => { assert!(value.is_empty()); CognitiveScope::AgentPrivate },
            1 => CognitiveScope::WorkspacePrivate { workspace_sha256: value },
            _ => panic!("scope tag"),
        }
    }
    fn optional_word(&mut self) -> Option<u64> {
        match self.word() { 0 => None, 1 => Some(self.word()), _ => panic!("optional word") }
    }
    fn optional_text(&mut self) -> Option<String> {
        match self.word() { 0 => None, 1 => Some(self.text()), _ => panic!("optional text") }
    }
    fn side(&mut self) -> MemoryExplanation {
        let scope = self.scope();
        let content_sha256 = self.text();
        let verification = match self.word() {
            0 => MemoryVerification::Verified, 1 => MemoryVerification::Provisional,
            _ => panic!("verification"),
        };
        let lifecycle_tag = self.word();
        let reason = self.text();
        let lifecycle = match lifecycle_tag {
            0 => { assert!(reason.is_empty()); MemoryLifecycleState::Active },
            1 => MemoryLifecycleState::Tombstoned { reason },
            _ => panic!("lifecycle"),
        };
        let valid_from_unix_seconds = self.signed();
        let valid_to_unix_seconds = self.optional_word().map(|value| value as i64);
        let mut citations = Vec::new();
        for _ in 0..self.word() {
            let source_id = self.text();
            let revision = self.word();
            let scope = self.scope();
            let content_sha256 = self.text();
            citations.push(SourceRevalidationBinding {
                id: SourceRevisionId { source_id, revision }, scope, content_sha256,
            });
        }
        let kg_projection_generation = self.optional_word();
        let kg_projection_generation_sha256 = self.optional_text();
        MemoryExplanation {
            memory: MemoryRevisionRecord {
                id: 0, scope, content: String::new(), content_sha256, verification,
                lifecycle, valid_from_unix_seconds, valid_to_unix_seconds,
                supersedes_revision: None, citations: Vec::new(),
            }, citations, kg_projection_generation, kg_projection_generation_sha256,
        }
    }
}
fn main() {
    use std::io::{Read, Write};
    let mut raw = Vec::new();
    std::io::stdin().read_to_end(&mut raw).unwrap();
    let mut reader = Reader { raw: &raw, at: 0 };
    let mut output = Vec::new();
    for _ in 0..reader.word() {
        let now = reader.signed();
        let current = reader.side();
        let expected = reader.side();
        let binding = MemoryRevalidationBinding {
            memory: 0, scope: expected.memory.scope,
            content_sha256: expected.memory.content_sha256,
            verification: expected.memory.verification, lifecycle: expected.memory.lifecycle,
            valid_from_unix_seconds: expected.memory.valid_from_unix_seconds,
            valid_to_unix_seconds: expected.memory.valid_to_unix_seconds,
            citations: expected.citations,
            kg_projection_generation: expected.kg_projection_generation,
            kg_projection_generation_sha256: expected.kg_projection_generation_sha256,
        };
        let result = original(current, &binding, now).unwrap();
        let code: u64 = match result {
            RevalidationStatus::Current(_) => 0,
            RevalidationStatus::Stale(value) => match value {
                RevalidationDrift::Scope => 1, RevalidationDrift::ContentHash => 2,
                RevalidationDrift::Verification => 3, RevalidationDrift::Lifecycle => 4,
                RevalidationDrift::Validity => 5, RevalidationDrift::CitationSet => 6,
                RevalidationDrift::SourceHash => 7, RevalidationDrift::KgProjectionGeneration => 8,
                RevalidationDrift::KgProjectionGenerationDigest => 9,
                RevalidationDrift::NotEligible => 10,
                RevalidationDrift::HeadRevision => panic!("head stays in original transaction host"),
            },
        };
        output.extend_from_slice(&code.to_le_bytes());
    }
    assert_eq!(reader.at, reader.raw.len());
    std::io::stdout().write_all(&output).unwrap();
}
'''


def build_original(work, report, rustc=None):
    manifest_raw = (FIXTURES / 'original.json').read_bytes()
    manifest = json.loads(manifest_raw)
    sources = {}
    bindings = []
    for row in manifest['files']:
        path = FIXTURES / row['fixture']
        raw = path.read_bytes()
        identity = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        require(identity == row['git_blob'] and sha(raw) == row['sha256'], 'frozen original source changed')
        sources[row['fixture']] = raw.decode()
        bindings.append({'path': str(path), 'bytes': len(raw), 'sha256': sha(raw), 'git_blob': identity})
    owner = sources['cognitive_retrieval.rs.txt']
    model = sources['cognitive_model.rs.txt']
    method = declaration(owner, '    async fn revalidate_memory_candidate_tx(')
    start = method.index('        let memory = &explanation.memory;')
    end = method.index('        Ok(RevalidationStatus::Current(Box::new(explanation)))')
    end += len('        Ok(RevalidationStatus::Current(Box::new(explanation)))')
    body = method[start:end]
    eligible = declaration(owner, 'fn eligible(')
    declarations = [
        '#![allow(dead_code)]',
        'type Sha256Digest = String; type SourceEventId = String; type MemoryRevisionId = u64; type ProjectionGeneration = u64;',
        '#[derive(Debug)] struct CognitiveStoreError;',
    ]
    for source, markers in [(model, ('pub enum CognitiveScope {', 'pub enum MemoryVerification {',
                                   'pub enum MemoryLifecycleState {', 'pub struct SourceRevisionId {',
                                   'pub struct MemoryRevisionRecord {')),
                            (owner, ('pub struct SourceRevalidationBinding {', 'pub struct MemoryExplanation {',
                                     'pub struct MemoryRevalidationBinding {', 'pub enum RevalidationDrift {',
                                     'pub enum RevalidationStatus {'))]:
        for marker in markers:
            derives = 'Clone, Debug, Eq, PartialEq'
            if marker == 'pub enum CognitiveScope {':
                # Retain the original Default derive required by #[default].
                derives += ', Default'
            declarations += ['#[derive(' + derives + ')]', declaration(source, marker)]
    declarations += [
        'type SourceCitationRecord = SourceRevalidationBinding;',
        'fn original(explanation: MemoryExplanation, binding: &MemoryRevalidationBinding, now_unix_seconds: i64) -> Result<RevalidationStatus, CognitiveStoreError> {\n' + body + '\n}',
        eligible, HARNESS,
    ]
    code = ('\n'.join(declarations) + '\n').encode()
    work.mkdir(parents=True, exist_ok=False)
    source = work / 'original.rs'
    source.write_bytes(code)
    requested = rustc or os.environ.get('RUSTC') or shutil.which('rustc')
    require(requested is not None, 'explicit original Rust compiler required')
    compiler = Path(requested).absolute()
    require(compiler.is_file(), 'original Rust compiler does not exist')
    version = subprocess.check_output([str(compiler), '--version', '--verbose'], timeout=30).decode()
    require(version.splitlines()[0].split()[1] == '1.96.0', 'original Rust version differs')
    sysroot = Path(subprocess.check_output([str(compiler), '--print', 'sysroot'], timeout=30).decode().strip()).resolve(strict=True)
    tool_paths = {compiler.resolve(strict=True), (sysroot / 'bin/rustc').resolve(strict=True)}
    tool_paths.update(path.resolve(strict=True) for path in (sysroot / 'lib').glob('*rustc_driver*'))
    tool_paths.update(path.resolve(strict=True) for path in (sysroot / 'lib').glob('*LLVM*'))
    require(any('rustc_driver' in str(path) for path in tool_paths), 'original compiler driver missing')
    tool_inputs = {str(path): sha(path.read_bytes()) for path in sorted(tool_paths)}
    report.setdefault('inputs', {}).update(tool_inputs)
    profiles, binaries = {}, {}
    for name, optimization, overflow in [('checked', '0', 'yes'), ('optimized', '3', 'no')]:
        binary = work / ('original-' + name)
        command = [str(compiler), '--edition=2024', '-C', 'opt-level=' + optimization,
                   '-C', 'overflow-checks=' + overflow, str(source), '-o', str(binary)]
        result = subprocess.run(command, capture_output=True, timeout=120)
        (work / ('compile-' + name + '.stdout')).write_bytes(result.stdout)
        (work / ('compile-' + name + '.stderr')).write_bytes(result.stderr)
        require(result.returncode == 0, 'original Rust decision compilation failed: ' + name)
        profiles[name] = {'command': command, 'exit_code': result.returncode,
                          'binary_sha256': sha(binary.read_bytes()), 'compile_limit_seconds': 120}
        binaries[name] = binary
        report['inputs'][str(binary)] = profiles[name]['binary_sha256']
    report['inputs'][str(source)] = sha(code)
    report['original'] = {'frozen_source': manifest, 'fixture_inputs': bindings,
        'manifest_sha256': sha(manifest_raw), 'decision_original_sha256': sha(body.encode()),
        'eligible_original_sha256': sha(eligible.encode()), 'harness_sha256': sha(code),
        'profiles': profiles, 'compiler': version.strip(), 'tool_inputs': tool_inputs,
        'database_and_head_revision_checks_excluded': True,
        'owner_types_equal_projection': 'Only unrelated fields are dummy; original declarations, Vec order, Option, String and u64 derived equality retained.'}
    return binaries
