import hashlib,json,pathlib,tarfile
root=pathlib.Path('/home/qian-qi/hepta-memory-current-cut-dcd208d0bfcd')
final=json.loads((root/'native-visibility-02/receipt.json').read_text())
assert final['complete'] and final['exit_code']==0 and final['tests_passed']==1
manifest=json.loads((root/'FINAL_SOURCE_MANIFEST.pending-visibility.json').read_text())
manifest['visibility_test_status']='complete: final source compiled and one actual relevant test passed; previous eight runtime tests retained as separate source version'
manifest['final_visibility_qualification']={'job_id':'1a24ba1fb54-e37d-13f9c','exit':0,'tests':1,'wall_seconds':final['wall_seconds'],'child_user_seconds':final['child_user_seconds'],'child_system_seconds':final['child_system_seconds'],'source_unchanged':all(final['source_after'][p]==v['sha256'] for p,v in final['expected_source'].items())}
assert manifest['final_visibility_qualification']['source_unchanged']
(root/'FINAL_SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
original=json.loads((root/'native-attempt-01/receipt.json').read_text())
readme='''# Actual current-cut Memory owner qualification

The narrow Unix host wrapper now uses a real AuthorityLeaseRegistry verifier,
a protected host clock, an independently retained file frontier, and the original
CognitiveStore::open_with_recovery. Every supported private source/Memory/Replay
grant mutation publishes durable Pending before the SQLite operation and returns
success only after the new exact cut is acknowledged Current. Pending and
Provisioning refuse cold recovery. There is no legacy-open fallback.

## Source and executed checks

The native copy verified all 11,434 non-qualification blobs of upstream 9c0dd24,
then all 28 product changes needed for the full e2ca841 composition (including
eleven files inherited from its base). It verified 11,451 composed blobs before
adding three new source files and the four-file lib/export overlay. Its local
projection commit is explicitly not the upstream commit.

The first native test stage executed eight tests and all passed (77.920 seconds
of nextest execution, 339.88891962193884 seconds including compilation). They use
actual registry grants, protected file-backed clock and authority frontiers, and
SQLite. They cover mutation followed by exact-cut cold recovery; restoring only
an older Cognitive image; both sides of a local-commit Pending interruption;
existing-directory bootstrap refusal; real revocation; changed scope/epoch and
deserialized token refusal; actual source/Memory/grant/revoke cut advancement;
and ordinary Memory failure retaining Pending. Authored local test inputs are
not real teacher or user trajectories. The interruption cases are deterministic
durable-boundary injections, not physical power-cut experiments.

The scoped fix command subsequently exited 0 after 197.63534182216972 seconds and
did not change any candidate source. It modified two pre-existing Agentd files.
The first runner had named cognitive_context.rs under the wrong crate in its
repair allowance. Its scope guard correctly stopped the overall job with exit 1;
that original failure, source snapshots, logs and diff are preserved.

Finalization saved both automatic changes, restored each file to its exact
composition bytes, ran formatting, and reverified all 11,450 composition blobs
outside the changed lib. No outside change remains. Its receipt field
fmt_wall_seconds includes the subsequent full source verification; treat it as
the finalization interval, not isolated formatter cost.

One deliberate API restriction followed: production_authority changed from pub
to pub(super), preventing ordinary external callers from taking the internal
material through this getter. Runtime bodies, the host wrapper and tests were
unchanged. A separate final native job compiled this exact source and ran the
scope/private-token case: one test passed (0.585 seconds of nextest execution).
It did not repeat the eight tests or the successful fix. This does not turn
same-process malicious host code into a sandbox threat model.

The final native job wall time, CPU and exact source hashes are in
native-visibility-02/receipt.json. Both original job terminal receipts are saved
alongside the logs. The final four source blob identities are in
FINAL_SOURCE_MANIFEST.json. Integrators should merge LIB_EXPORTS.rs.txt into
their own combined lib.rs rather than overwrite other agent modules.

## Operational meaning and remaining boundary

Private production material is derived only after a genuine current registry
token is consumed, and the verifier rechecks the original grant. Public JSON
alone is not the verifier. Scope commits the actual canonical owner/root,
registry/epoch, independent-cut custody assertion, self workspace and exact
Replay purpose. The registry's bounded dispatch boundary around Pending CAS is
the declared admission point. Later revocation denies later operations; it does
not invent cancellation of an already admitted operation.

Validation or authorization failure before Pending publication may leave the old
Current unchanged. After acknowledged Pending, ordinary mutation errors,
cancellation, anchor failure or uncertain publication never republish previous
as current. Availability recovery of Pending remains a separate, unimplemented
authenticated reconciliation problem.

The original Replay callback result and source_postcheck remain separate and
are passed through unchanged. ModelUpdate still requires its genuine exact
lease and strict journal. The wrapper grants no Outcome, independent usefulness,
adoption, FinalUse or chain reward. Real private teacher pairing, actual binary
integration and host deployment remain separate qualifications; a fresh-only
test cannot be relabelled as a deployed cold-recovery result.

The host must retain the Memory frontier, actual registry frontier and clock
floor outside the Cognitive rollback domain. A custody digest cannot attest
that fact. Restoring all trusted domains together remains outside the claim.
FileAuthorityFrontierStore has a 16 MiB history limit and validates the complete
history; clock checks also persist a floor. Capacity or uncertain storage state
fences rather than clearing history. This evidence establishes no continuous
high-frequency 20-hour daemon capacity or training speedup.

## Archive inputs

input-source-bundle-02.tar.gz is a separately published source-input artifact:
SHA256 1240223c7095f450f8bf969a352fe13854b69c644a3a3a31c0e1de58a1820f82,
Git blob 0249d62869fd05f70105cfa8a8b6fddf0fc61b6c. It contains the exact original
five candidate files, the pre-test manifest, the complete baseline projection
list and all 28 pinned product overlays. A cloud reconnect interrupted the first
transport bundle; no partial transport was reported as a completed source copy.
The replacement source bytes and baseline manifest matched their original seals.

This qualification archive preserves initial/final source snapshots, every
native stage log and receipt, the scope failure, exact restoration, final
visibility-only check, final manifest and the conditional crash-safety argument.
'''
(root/'README.md').write_text(readme)
names=['SOURCE_PROJECTION_RECEIPT.json','FINAL_SOURCE_MANIFEST.pending-visibility.json','FINAL_SOURCE_MANIFEST.json','INTERIM_PUBLICATION.json','CRASH_SAFETY_ARGUMENT.md','README.md','prepare-source.py','native-runner-01.py','native-visibility-runner-02.py','finalize-01.py','PROCESS_STATUS.native-attempt-01.json','PROCESS_STATUS.native-visibility-02.json','PROCESS_STATUS.finalization-01.json']
for sub in ['native-attempt-01','finalization-01','native-visibility-02']:
 names += [p.relative_to(root).as_posix() for p in sorted((root/sub).rglob('*')) if p.is_file()]
for name in ['cognitive_current_cut_authority.rs','cognitive_current_cut_host.rs','cognitive_current_cut_host_tests.rs','LIB_EXPORTS.rs.txt','PROTOCOL.zh-CN.md','SOURCE_MANIFEST.json']:
 names.append('candidate-input-01/'+name)
assert len(names)==len(set(names))
members=[]
for name in sorted(names):
 p=root/name;assert p.is_file() and not p.is_symlink()
 b=p.read_bytes();members.append({'path':name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()})
archive=root/'current-cut-native-qualification.tar.gz'
with tarfile.open(archive,'w:gz') as tar:
 for x in members:tar.add(root/x['path'],arcname=x['path'])
b=archive.read_bytes()
meta={'schema':'hepta.current-cut-native-archive.v1','archive':archive.name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),'members':members,'native_attempt01_whole_job_exit':1,'native_attempt01_actual_tests_passed':8,'final_visibility_job_exit':0,'final_visibility_tests_passed':1}
(root/'NATIVE_ARCHIVE_MANIFEST.json').write_text(json.dumps(meta,indent=2)+'\n')
print(json.dumps({k:v for k,v in meta.items() if k!='members'}),flush=True)
print('members='+str(len(members)),flush=True)
