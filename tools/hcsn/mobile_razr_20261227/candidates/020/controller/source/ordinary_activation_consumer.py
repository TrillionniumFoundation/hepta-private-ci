"""Read-only consumer for the single inserted ordinary helper activation.

The exact old ordinary driver owns create, UI input, live lease and stop. This
module never launches a helper or calls an Android power/input API. Historical
activation evidence does not grant current input/lease authority.
"""
import base64
import hashlib
import json
import re
import shlex
import time
import uuid

DEX_SHA = 'c418464c4b9ed7ac55c9d444ca6428c0e7a3cc22bb05a238d6ea447cc377a489'
DEX_BYTES = 111940
ORIGINAL_DEX_SHA = 'c8ed04c561d1ac6b395b2c03ad48b998da743973fc82a140519fa2de4ed61c54'
MIGRATION_UNBOUND = False
APK_SHA = 'd1a6dcfcc78f028d3aef2b1179c6e61157a4288e9a2fb429be9dc95861e741ee'
VERSION_CODE, VERSION_NAME = 568766020, '0.568766020.0-hcsn-local-bg'
PKG = 'org.trillionnium.hepta.local'
SCHEMA = 'hepta.ordinary-helper-power-activation.v1'
CONSUMER = 'hepta.ordinary-helper-activation-consumer.v1'
FILES = ('ordinary-power-activation-claim.json',
         'ordinary-power-activation-attempt.json', 'ordinary-power-activation.json')
MAX_RECORD = 262144
UUID = r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}'
ROOT = r'/data/local/tmp/hepta-vdisplay-profile-[0-9a-f]{32}'
PHYSICAL = {0: 'local:4630947043778501779', 1: 'local:4630947043778501780'}
COMMON = {
    'schema', 'phone_boot', 'session_root', 'generation', 'display_id', 'group_id',
    'display_unique_id', 'helper_uid', 'intent_key_sha256', 'helper_dex_sha256',
    'original_dex_sha256', 'handle_proof', 'handle_proof_sha256', 'authority_basis',
    'peer_display_authority', 'physical_display_authority', 'main_display_input_authority',
    'cleanup_authority', 'lease_renewal_authority', 'global_or_default_fallback',
    'initialization_deadline_elapsed_ms', 'lifetime_deadline_elapsed_ms',
    'maximum_external_calls', 'api', 'requires_original_on_readback_and_held_lease',
    'original_lease_verified', 'resource_absence_proven', 'business_success'}
RECORD_FIELDS = {'display_id', 'group_id', 'type', 'owner_uid', 'unique_id',
                 'owner_package', 'name', 'flags', 'remove_mode', 'state'}
POLICY_FIELDS = {'boot_id', 'session_root', 'generation', 'uid', 'context_user_id',
                 'current_user_id', 'device_id', 'keyguard_locked', 'keyguard_secure',
                 'device_locked', 'device_secure', 'trusted_permission',
                 'unlocked_permission', 'internal_window_permission',
                 'started_elapsed_ms', 'ended_elapsed_ms'}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def integer(value, label, low=0, high=2**63-1):
    need(type(value) is int and low <= value <= high, 'integer ' + label)
    return value


def text(value, label, maximum=512):
    need(type(value) is str and 0 < len(value) <= maximum and '\x00' not in value,
         'text ' + label)
    value.encode('utf-8', 'strict')
    return value


def canonical(value):
    def check(v):
        if v is None or type(v) is bool:
            return
        if type(v) is int:
            integer(v, 'canonical', -(2**63))
        elif type(v) is str:
            v.encode('utf-8', 'strict')
        elif type(v) is list:
            for item in v:
                check(item)
        elif type(v) is dict:
            for k, item in v.items():
                need(type(k) is str, 'canonical string key required')
                check(k)
                check(item)
        else:
            raise ValueError('noncanonical JSON scalar')
    check(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def strict_json(raw):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_RECORD, 'bounded full journal bytes required')
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    def bad_number(value):
        raise ValueError('noninteger/nonfinite JSON scalar')
    value = json.loads(raw.decode('utf-8', 'strict'), object_pairs_hook=pairs,
                       parse_float=bad_number, parse_constant=bad_number)
    need(type(value) is dict and raw == canonical(value) + b'\n',
         'exact helper canonical JSON bytes required')
    return value


def identity(row):
    return {k: v for k, v in row.items() if k != 'state'}


def display_record(row):
    need(type(row) is dict and set(row) == RECORD_FIELDS, 'exact full display row required')
    for k in ('display_id', 'group_id', 'type', 'owner_uid', 'flags', 'remove_mode', 'state'):
        integer(row[k], k, 0, 2**31-1)
    text(row['unique_id'], 'unique_id')
    text(row['name'], 'display name', 256)
    if row['display_id'] in (0, 1):
        need(row['type'] == 1 and row['owner_package'] is None
             and row['unique_id'] == PHYSICAL[row['display_id']], 'physical display identity differs')
    else:
        need(row['type'] == 5, 'unknown nonphysical display type')
        text(row['owner_package'], 'virtual owner package', 256)
    return row


def snapshot(value, common):
    need(type(value) is dict and set(value) == {'started_elapsed_ms', 'ended_elapsed_ms',
         'ids_before', 'ids_after', 'displays', 'policy'}, 'complete activation census required')
    begin, end = (integer(value[k], k) for k in ('started_elapsed_ms', 'ended_elapsed_ms'))
    need(begin <= end and end-begin <= 100 and end < common['initialization_deadline_elapsed_ms'],
         'activation census interval/budget differs')
    rows, first, last = value['displays'], value['ids_before'], value['ids_after']
    need(type(rows) is list and 3 <= len(rows) <= 32 and type(first) is list and type(last) is list
         and len(first) == len(last) == len(rows), 'complete bounded display census required')
    for ids in (first, last):
        need(all(type(x) is int and 0 <= x < 2**31 for x in ids) and len(set(ids)) == len(ids),
             'duplicate/unknown display IDs')
    need(set(first) == set(last), 'display membership changed during census')
    mapping = {}
    uniques = set()
    for row in rows:
        display_record(row)
        need(row['display_id'] not in mapping and row['unique_id'] not in uniques,
             'duplicate display identity')
        mapping[row['display_id']] = row
        uniques.add(row['unique_id'])
    target = common['display_id']
    need(set(mapping) == set(first) and {0, 1, target} <= set(mapping), 'census membership incomplete')
    need(identity(mapping[target]) == identity(common['handle_proof']['identity']),
         'actual create-returned handle identity differs')
    need(mapping[0]['group_id'] != mapping[1]['group_id']
         and common['group_id'] not in (mapping[0]['group_id'], mapping[1]['group_id']),
         'physical group has target authority')
    policy = value['policy']
    need(type(policy) is dict and set(policy) == POLICY_FIELDS, 'exact normalized policy required')
    for key, wanted in (('boot_id', common['phone_boot']), ('session_root', common['session_root']),
                        ('generation', common['generation'])):
        need(policy[key] == wanted, 'activation policy identity differs: ' + key)
    for key in ('uid', 'context_user_id', 'current_user_id', 'device_id', 'trusted_permission',
                'unlocked_permission', 'internal_window_permission'):
        need(type(policy[key]) is int and policy[key] == 0, 'credential/context/permission policy differs')
    for key in ('keyguard_secure', 'device_secure', 'device_locked'):
        need(policy[key] is False, 'secure or locked device refused')
    need(type(policy['keyguard_locked']) is bool, 'typed insecure keyguard observation required')
    pb = integer(policy['started_elapsed_ms'], 'policy begin')
    pe = integer(policy['ended_elapsed_ms'], 'policy end')
    need(begin <= pb <= pe <= end, 'policy not inside full display census')
    return mapping


def common_record(value, state):
    need(type(value) is dict and COMMON <= set(value), 'complete common activation fields required')
    c = {k: value[k] for k in COMMON}
    need(c['schema'] == SCHEMA and c['helper_dex_sha256'] == DEX_SHA
         and c['original_dex_sha256'] == ORIGINAL_DEX_SHA
         and c['phone_boot'] == state['phone_boot'] and re.fullmatch(UUID, c['phone_boot'])
         and c['session_root'] == state['remote'] and re.fullmatch(ROOT, c['session_root'])
         and c['generation'] == state['generation'] and re.fullmatch(UUID, c['generation']),
         'activation code/boot/session/generation differs')
    for key, wanted in (('display_id', state['display_id']), ('group_id', state['display_group_id']),
                        ('helper_uid', 0), ('maximum_external_calls', 1)):
        need(type(c[key]) is int and c[key] == wanted, 'typed common identity differs: ' + key)
    need(c['display_id'] > 1 and c['group_id'] > 0, 'physical target/group forbidden')
    need(c['authority_basis'] == 'current_create_returned_handle_only'
         and c['api'] == 'android.os.PowerManager.wakeUp(long,int,java.lang.String,int)'
         and c['requires_original_on_readback_and_held_lease'] is True, 'scoped activation contract differs')
    for key in ('peer_display_authority', 'physical_display_authority', 'main_display_input_authority',
                'cleanup_authority', 'lease_renewal_authority', 'global_or_default_fallback',
                'original_lease_verified', 'resource_absence_proven', 'business_success'):
        need(c[key] is False, 'unexpected authority/success claim: ' + key)
    initial = integer(c['initialization_deadline_elapsed_ms'], 'original initialization deadline', 1)
    lifetime = integer(c['lifetime_deadline_elapsed_ms'], 'original lifetime deadline', 1)
    need(initial <= lifetime, 'original absolute deadlines differ')
    proof = c['handle_proof']
    need(type(proof) is dict and set(proof) == {'origin', 'generation', 'session_root', 'identity',
         'actual_helper_dex_sha256', 'phone_boot'}, 'complete live handle proof required')
    need(proof['origin'] == 'live_original_VirtualDisplay_handle'
         and proof['generation'] == c['generation'] and proof['session_root'] == c['session_root']
         and proof['actual_helper_dex_sha256'] == DEX_SHA and proof['phone_boot'] == c['phone_boot']
         and c['handle_proof_sha256'] == digest(canonical(proof)), 'handle proof preimage/hash differs')
    target = display_record(proof['identity'])
    need(target['display_id'] == c['display_id'] and target['group_id'] == c['group_id']
         and target['type'] == 5 and target['owner_uid'] == 0 and target['flags'] == 7040
         and target['remove_mode'] == 1 and target['owner_package'] == 'com.android.shell'
         and target['name'] == 'Hepta public own-group probe-' + c['generation']
         and target['unique_id'] == c['display_unique_id'] and c['generation'] in target['unique_id'],
         'new handle identity/policy differs')
    def part(s):
        return str(len(s.encode('utf-16-be'))//2) + ':' + s
    key = ''.join(part(s) for s in (c['phone_boot'], c['generation'], str(c['display_id']), c['display_unique_id']))
    need(c['intent_key_sha256'] == digest(key.encode('utf-8')), 'activation intent key preimage differs')
    return c


def same_census(left, right):
    need(set(left) == set(right) and all(identity(left[k]) == identity(right[k]) for k in left),
         'activation display/whole-group identity changed')


def singleton(rows, common):
    need([row['display_id'] for row in rows.values() if row['group_id'] == common['group_id']]
         == [common['display_id']], 'ordinary OFF activation has an unowned group peer')


def validate_records(documents, state, created, before_power):
    """Pure actual-wire parser; a success string or a hash shape is insufficient."""
    require_product(state)
    need(type(documents) is dict and set(documents) == set(FILES), 'all three journal presence states required')
    claim, attempt, final = (documents[k] for k in FILES)
    need(type(claim) is dict and type(final) is dict, 'missing activation claim/final: reconcile original launch')
    common = common_record(claim, state)
    need(common_record(final, state) == common, 'claim/final common binding differs')
    if attempt is not None:
        need(type(attempt) is dict and common_record(attempt, state) == common, 'attempt common binding differs')
    need(set(claim) == COMMON | {'stage', 'claimed_elapsed_ms', 'before'}
         and claim['stage'] == 'CLAIMED_BEFORE_WAKE', 'exact initial claim required')
    base = snapshot(claim['before'], common)
    ct = integer(claim['claimed_elapsed_ms'], 'claim time')
    need(claim['before']['ended_elapsed_ms'] <= ct < common['initialization_deadline_elapsed_ms']
         and 0 < common['initialization_deadline_elapsed_ms']-claim['before']['started_elapsed_ms'] <= 20000
         and 0 < common['lifetime_deadline_elapsed_ms']-claim['before']['started_elapsed_ms'] <= 900000,
         'claim/lifetime exceeds original startup budget')
    final_keys = COMMON | {'stage', 'error', 'finished_elapsed_ms', 'durable_attempt_recorded',
        'core_wake_requested', 'core_scoped_wake_returned', 'actual_scoped_wake_calls',
        'scoped_wake_returned', 'api_boundary_natural_on', 'initial_unknown_reads',
        'before', 'before_call', 'after'}
    requested = final.get('core_wake_requested')
    need(type(requested) is bool, 'typed core call status required')
    if requested:
        final_keys.add('last_call_census')
    need(set(final) == final_keys, 'complete successful final fields differ')
    need(final['error'] is None and final['before'] == claim['before'], 'activation failed or initial census changed')
    for key in ('durable_attempt_recorded', 'core_scoped_wake_returned', 'scoped_wake_returned', 'api_boundary_natural_on'):
        need(type(final[key]) is bool, 'typed final outcome required')
    need(final['durable_attempt_recorded'] == (attempt is not None), 'durable attempt presence differs')
    calls = integer(final['actual_scoped_wake_calls'], 'actual call count', 0, 1)
    unknown = integer(final['initial_unknown_reads'], 'UNKNOWN read count', 0, 200)
    need(final['core_scoped_wake_returned'] == final['scoped_wake_returned'] == (calls == 1)
         and (not calls or requested), 'actual/core API outcomes disagree')
    pre, post = snapshot(final['before_call'], common), snapshot(final['after'], common)
    same_census(base, pre)
    same_census(base, post)
    need(ct <= final['before_call']['started_elapsed_ms'] <= final['before_call']['ended_elapsed_ms']
         <= final['after']['started_elapsed_ms'], 'successful activation observation order differs')
    ft = integer(final['finished_elapsed_ms'], 'finish time')
    need(final['after']['ended_elapsed_ms'] <= ft < common['initialization_deadline_elapsed_ms']
         and post[common['display_id']]['state'] in (0, 1, 2), 'final startup state/time differs')
    if attempt is not None:
        need(set(attempt) == COMMON | {'stage', 'recorded_elapsed_ms', 'before_call'}
             and attempt['stage'] == 'ATTEMPT_DURABLE_BEFORE_API', 'exact durable attempt required')
        ar = snapshot(attempt['before_call'], common)
        same_census(base, ar)
        singleton(ar, common)
        at = integer(attempt['recorded_elapsed_ms'], 'attempt time')
        need(ar[common['display_id']]['state'] == 1 and ct <= attempt['before_call']['started_elapsed_ms']
             <= attempt['before_call']['ended_elapsed_ms'] <= at <= final['before_call']['started_elapsed_ms'],
             'durable OFF intent must precede any API boundary')
        singleton(pre, common)
    if requested:
        last = snapshot(final['last_call_census'], common)
        same_census(base, last)
        singleton(last, common)
        need(attempt is not None and pre[common['display_id']]['state'] == 1
             and final['before_call']['ended_elapsed_ms'] <= final['last_call_census']['started_elapsed_ms']
             <= final['last_call_census']['ended_elapsed_ms'] <= final['after']['started_elapsed_ms'],
             'API boundary lacks fresh ordered exclusive ownership')
    target = common['display_id']
    if calls == 1:
        need(final['stage'] == 'WAKE_RETURNED_AWAIT_ORIGINAL_LEASE' and requested
             and last[target]['state'] == 1 and final['api_boundary_natural_on'] is False,
             'single scoped wake outcome differs')
    elif attempt is None:
        need(final['stage'] == 'ALREADY_ON_AWAIT_ORIGINAL_LEASE' and not requested
             and pre[target]['state'] == 2 and final['api_boundary_natural_on'] is False,
             'already-ON zero-call outcome differs')
    else:
        need(final['stage'] == 'NATURAL_ON_AWAIT_ORIGINAL_LEASE'
             and final['api_boundary_natural_on'] == requested
             and (last[target]['state'] == 2 if requested else pre[target]['state'] == 2),
             'natural-ON zero-call outcome differs')
    # Independently bind activation to the unchanged created/held-lease protocol.
    need(type(created) is dict and created.get('status') == 'created'
         and all(type(created.get(k)) is int and created[k] == state[k]
                 for k in ('display_id', 'display_group_id', 'pid'))
         and created.get('generation') == state['generation'] and created.get('uid') == 0,
         'original created process/display identity differs')
    need(type(state.get('pid')) is int and state['pid'] > 1, 'actual helper PID required')
    display = created.get('display_readback')
    need(type(display) is dict and display == state['bound_display_readback'], 'original created display binding differs')
    lease = created.get('screen_power_lease')
    need(type(lease) is dict and lease == state['bound_screen_power_lease'], 'original created lease binding differs')
    mapping = {'display_group_id': 'group_id', 'display_unique_id': 'unique_id',
               'display_owner_uid': 'owner_uid', 'display_owner_package': 'owner_package',
               'display_name': 'name', 'display_flags': 'flags', 'remove_mode': 'remove_mode'}
    proof = common['handle_proof']['identity']
    need(all(display.get(key) == proof[value] for key, value in mapping.items())
         and display.get('state') == 2 and display.get('physical_main_group_id') == base[0]['group_id']
         and display.get('physical_cover_group_id') == base[1]['group_id'], 'created ON display differs from activated handle')
    need(lease.get('wake_lock_held') is True and lease.get('display_state') == 2
         and lease.get('wake_up_called') is False and lease.get('display_id') == target
         and lease.get('display_group_id') == common['group_id']
         and lease.get('display_unique_id') == common['display_unique_id']
         and lease.get('deadline_elapsed_ms') == common['lifetime_deadline_elapsed_ms']
         and type(lease.get('acquired_elapsed_ms')) is int and ft <= lease['acquired_elapsed_ms']
         < common['lifetime_deadline_elapsed_ms'], 'activation does not substitute for original ON and held lease')
    need(type(before_power) is dict and type(before_power.get('displays')) is dict,
         'original pre-create complete power census required')
    old = {int(k): v for k, v in before_power['displays'].items()}
    need(target not in old and common['display_unique_id'] not in [r.get('unique_id') for r in old.values()],
         'create-returned target was not fresh in the pre-create census')
    for did in (0, 1):
        need(did in old and old[did].get('type') == 'INTERNAL'
             and old[did].get('display_id') == did and old[did].get('unique_id') == base[did]['unique_id']
             and old[did].get('group_id') == base[did]['group_id'], 'physical create baseline identity/group differs')
    return {'schema': CONSUMER, 'helper_dex_sha256': DEX_SHA, 'apk_sha256': APK_SHA,
        'phone_boot': common['phone_boot'], 'session_root': common['session_root'],
        'generation': common['generation'], 'display_id': target, 'group_id': common['group_id'],
        'handle_proof_sha256': common['handle_proof_sha256'], 'intent_key_sha256': common['intent_key_sha256'],
        'stage': final['stage'], 'actual_scoped_wake_calls': calls, 'initial_unknown_reads': unknown,
        'lifetime_deadline_elapsed_ms': common['lifetime_deadline_elapsed_ms'],
        'whole_census_identity_verified': True, 'original_created_and_held_lease_verified': True,
        'activation_is_current_lease_authority': False, 'activation_is_input_authority': False,
        'peer_display_authority': False, 'cleanup_authority': False, 'business_success': False,
        'automatic_retry': False}


def require_product(state):
    need(not MIGRATION_UNBOUND and type(APK_SHA) is str and state.get('apk_sha256') == APK_SHA and type(state.get('version_code')) is int
         and state['version_code'] == VERSION_CODE and state.get('version_name') == VERSION_NAME,
         'exact signed qualified ordinary product required')


def dex_mode_script(remote):
    need(type(remote) is str and re.fullmatch(ROOT, remote), 'fresh helper root required')
    q = shlex.quote
    root, path = q(remote), q(remote + '/probe.dex')
    fmt = q('%d|%i|%u|%g|%a|%h|%s|%Y|%Z')
    return '\n'.join(['set -eu', 'test -d ' + root, 'test ! -L ' + root,
        'root_before=$(stat -c ' + q('%d|%i|%u|%g|%a') + ' ' + root + ')',
        'test "$(stat -c %a ' + root + ')" = 700',
        'case "$(stat -c %u ' + root + ')" in 0|2000) ;; *) exit 80;; esac',
        'test -f ' + path, 'test ! -L ' + path,
        'before=$(stat -c ' + fmt + ' ' + path + ')',
        'case "$(stat -c %u ' + path + ')" in 0|2000) ;; *) exit 81;; esac',
        'case "$(stat -c %a ' + path + ')" in 600|644|664|666) ;; *) exit 82;; esac',
        'test "$(stat -c %h ' + path + ')" = 1',
        'test "$(stat -c %s ' + path + ')" = ' + str(DEX_BYTES),
        'hash_before=$(sha256sum ' + path + ')',
        'test "$hash_before" = ' + q(DEX_SHA + '  ' + remote + '/probe.dex'),
        'chmod 0600 ' + path,
        'test -f ' + path, 'test ! -L ' + path,
        'after=$(stat -c ' + fmt + ' ' + path + ')',
        'hash_after=$(sha256sum ' + path + ')',
        'test "$hash_before" = "$hash_after"',
        'test "$(stat -c %a ' + path + ')" = 600',
        'root_after=$(stat -c ' + q('%d|%i|%u|%g|%a') + ' ' + root + ')',
        'test "$root_before" = "$root_after"', 'test ! -L ' + root,
        "printf '%s\\n' HEPTA_NEW_DEX_MODE_V1 \"$root_before\" \"$before\" \"$hash_before\" \"$after\" \"$hash_after\" \"$root_after\" END_HEPTA_NEW_DEX_MODE_V1"])


def dex_mode_receipt(raw, remote):
    need(type(raw) is bytes and len(raw) <= 4096, 'complete bounded mode receipt required')
    lines = raw.decode('ascii').splitlines()
    need(len(lines) == 8 and lines[0] == 'HEPTA_NEW_DEX_MODE_V1'
         and lines[-1] == 'END_HEPTA_NEW_DEX_MODE_V1' and raw.endswith(b'\n'), 'mode wire incomplete')
    root, before, after = lines[1].split('|'), lines[2].split('|'), lines[4].split('|')
    need(lines[1] == lines[6] and len(root) == 5 and len(before) == len(after) == 9
         and all(re.fullmatch('[0-9]+', x) for x in root + before + after), 'mode metadata missing')
    need(int(root[1]) > 0 and root[2] in ('0', '2000') and root[4] == '700', 'new root identity differs')
    need(before[4] in ('600', '644', '664', '666') and after[4] == '600'
         and before[2] in ('0', '2000') and before[5] == '1' and int(before[6]) == DEX_BYTES
         and all(before[i] == after[i] for i in (0, 1, 2, 3, 5, 6, 7)) and int(before[1]) > 0,
         'mode changed another inode/owner/content or unexpected permission bits')
    need(lines[3] == lines[5] == DEX_SHA + '  ' + remote + '/probe.dex', 'exact helper hashes differ')
    return {'schema': CONSUMER + '.new-dex-mode', 'remote': remote + '/probe.dex',
        'bytes': DEX_BYTES, 'sha256': DEX_SHA, 'mode_after': '0600',
        'root_metadata': lines[1], 'before_metadata': lines[2], 'after_metadata': lines[4],
        'inode_owner_bytes_preserved': True, 'only_new_session_file': True,
        'helper_launch_precedes_mode_change': False, 'automatic_retry': False}


def prepare_new_dex(phone, state, out, session, driver):
    need(not state.get('helper_launch_attempted') and not state.get('ui_launch_attempted')
         and not state.get('ordinary_dex_mode_attempted') and not state.get('generation')
         and not state.get('ordinary_activation'), 'only this never-launched new nonce may set DEX mode')
    script = dex_mode_script(state['remote'])
    state['ordinary_dex_mode_attempted'] = True
    driver.persist(session, state)
    phone.scripts.add(script)
    _, raw = phone.command(['run-as', PKG, 'su', '-c', script], 'new-owned-dex-private-mode', timeout=10)
    driver.put(out / 'NEW-DEX-MODE.stdout', raw)
    value = dex_mode_receipt(raw, state['remote'])
    driver.put(out / 'NEW-DEX-MODE.json', driver.encoded(value))
    state['ordinary_dex_mode_verified'] = driver.reference(out / 'NEW-DEX-MODE.json')
    driver.persist(session, state)


def read_script(remote, nonce):
    """Fixed three public journals only; no writes, private app data or retries."""
    need(type(remote) is str and re.fullmatch(ROOT, remote), 'exact current helper root required')
    need(type(nonce) is str and re.fullmatch('[0-9a-f]{32}', nonce), 'fresh read framing nonce required')
    q = shlex.quote
    lines = ['set -eu', 'test -d ' + q(remote), 'test ! -L ' + q(remote),
        'root_before=$(stat -c ' + q('%d|%i|%u|%g|%a') + ' ' + q(remote) + ')',
        "printf '%s\\n' " + q('HEPTA_ORDINARY_ACTIVATION_' + nonce),
        "printf '%s\\n' \"$root_before\""]
    for index, name in enumerate(FILES):
        path = q(remote + '/' + name)
        lines += ["printf '%s\\n' " + q('FILE_' + str(index)),
            'if [ -f ' + path + ' ] && [ ! -L ' + path + ' ]; then',
            '  before=$(stat -c ' + q('%d|%i|%u|%g|%a|%h|%s|%Y|%Z') + ' ' + path + ')',
            "  printf '%s\\n' PRESENT \"$before\"",
            '  head -c ' + str(MAX_RECORD+1) + ' ' + path + ' | base64',
            "  printf '\\n%s\\n' END_DATA",
            '  after=$(stat -c ' + q('%d|%i|%u|%g|%a|%h|%s|%Y|%Z') + ' ' + path + ')',
            '  test "$before" = "$after"', '  test ! -L ' + path,
            "  printf '%s\\n' \"$after\"",
            'elif [ ! -e ' + path + ' ] && [ ! -L ' + path + ' ]; then',
            "  printf '%s\\n' ABSENT", '  test ! -e ' + path, '  test ! -L ' + path,
            'else exit 81; fi']
    lines += ['root_after=$(stat -c ' + q('%d|%i|%u|%g|%a') + ' ' + q(remote) + ')',
        'test "$root_before" = "$root_after"', 'test -d ' + q(remote), 'test ! -L ' + q(remote),
        "printf '%s\\n' \"$root_after\" " + q('END_HEPTA_ORDINARY_ACTIVATION_' + nonce)]
    return '\n'.join(lines)


def parse_wire(raw, nonce):
    need(type(raw) is bytes and len(raw) <= 1100000, 'bounded full activation read required')
    lines = raw.decode('ascii', 'strict').splitlines()
    position = 0
    def pop():
        nonlocal position
        need(position < len(lines), 'truncated activation wire')
        line = lines[position]
        position += 1
        return line
    need(pop() == 'HEPTA_ORDINARY_ACTIVATION_' + nonce, 'activation wire nonce differs')
    root = pop()
    parts = root.split('|')
    need(len(parts) == 5 and all(re.fullmatch('[0-9]+', x) for x in parts)
         and int(parts[0]) >= 0 and int(parts[1]) > 0 and int(parts[2]) in (0, 2000)
         and parts[4] == '700', 'private current root metadata differs')
    records = {}
    for index, name in enumerate(FILES):
        need(pop() == 'FILE_' + str(index), 'activation file order differs')
        status = pop()
        if status == 'ABSENT':
            records[name] = None
            continue
        need(status == 'PRESENT', 'unknown activation presence')
        before = pop()
        meta = before.split('|')
        need(len(meta) == 9 and all(re.fullmatch('[0-9]+', x) for x in meta)
             and int(meta[1]) > 0 and meta[2] == '0' and meta[4] == '600'
             and meta[5] == '1' and 0 < int(meta[6]) <= MAX_RECORD,
             'private root-owned single-link bounded journal required')
        payload = []
        while True:
            line = pop()
            if line == 'END_DATA':
                break
            payload.append(line)
        need(pop() == before, 'journal metadata changed during read')
        value = base64.b64decode(''.join(payload), validate=True)
        need(len(value) == int(meta[6]), 'activation file truncated or grew')
        strict_json(value)
        records[name] = {'metadata': before, 'bytes': len(value), 'sha256': digest(value),
                         'data_base64': base64.b64encode(value).decode('ascii')}
    need(pop() == root and pop() == 'END_HEPTA_ORDINARY_ACTIVATION_' + nonce
         and position == len(lines) and raw.endswith(b'\n'), 'root identity/framing changed or trailing data')
    return {'schema': CONSUMER + '.read', 'root_metadata': root, 'files': records,
            'file_bytes_and_metadata_bracketed': True, 'atomic_snapshot_claimed': False,
            'read_only': True, 'missing_records_are_not_success': True}


def documents(bundle):
    need(type(bundle) is dict and bundle.get('schema') == CONSUMER + '.read'
         and type(bundle.get('files')) is dict and set(bundle['files']) == set(FILES), 'complete read bundle required')
    result = {}
    for name, row in bundle['files'].items():
        if row is None:
            result[name] = None
            continue
        need(type(row) is dict and set(row) == {'metadata', 'bytes', 'sha256', 'data_base64'}, 'file record schema differs')
        raw = base64.b64decode(row['data_base64'], validate=True)
        need(len(raw) == row['bytes'] and digest(raw) == row['sha256'], 'saved activation bytes changed')
        result[name] = strict_json(raw)
    return result


def observe(phone, state, out, label, driver):
    need(re.fullmatch('[A-Za-z0-9-]+', label) is not None, 'bounded evidence label required')
    nonce = uuid.uuid4().hex
    script = read_script(state['remote'], nonce)
    phone.scripts.add(script)
    _, raw = phone.command(['run-as', PKG, 'su', '-c', script], label + '-journals', timeout=10)
    driver.put(out / (label + '-wire.txt'), raw)
    value = parse_wire(raw, nonce)
    driver.put(out / (label + '.json'), driver.encoded(value))
    return value, driver.reference(out / (label + '.json'))


def bind_created(bundle, ref, state, created, before, driver):
    summary = validate_records(documents(bundle), state, created, before['power'])
    state['ordinary_activation'] = {'schema': CONSUMER + '.binding', 'evidence': ref,
        'summary': summary, 'created': driver.reference(before['_created_path']),
        'precreate': driver.reference(before['_precreate_path'])}
    state['ordinary_activation_live_verified'] = None
    return summary


def bound(state, driver):
    require_product(state)
    binding = state.get('ordinary_activation')
    need(type(binding) is dict and set(binding) == {'schema', 'evidence', 'summary', 'created', 'precreate'}
         and binding['schema'] == CONSUMER + '.binding', 'new ordinary activation binding required')
    bundle = json.loads(driver.read_reference(binding['evidence']))
    created = json.loads(driver.read_reference(binding['created']))
    before = json.loads(driver.read_reference(binding['precreate']))
    summary = validate_records(documents(bundle), state, created, before['power'])
    need(summary == binding['summary'], 'activation binding summary changed')
    return bundle, summary


def before_live(phone, state, out, label, driver):
    prior, summary = bound(state, driver)
    fresh, ref = observe(phone, state, out, label + '-activation', driver)
    need(fresh == prior, 'original exclusive activation records/root changed: no replay')
    return summary, ref


def after_live(policy, state, summary, ref):
    display, lease = policy.get('display_readback'), policy.get('screen_power_lease')
    need(type(display) is dict and type(lease) is dict and policy.get('generation') == state['generation']
         and policy.get('display_id') == state['display_id'] and policy.get('pid') == state['pid']
         and display.get('display_unique_id') == state['bound_display_readback']['display_unique_id']
         and display.get('display_group_id') == summary['group_id'] and display.get('state') == 2
         and lease.get('deadline_elapsed_ms') == summary['lifetime_deadline_elapsed_ms']
         and lease.get('wake_lock_held') is True and lease.get('display_state') == 2,
         'activation cannot replace current original ON/held-lease policy')
    state['ordinary_activation_live_verified'] = {'evidence': ref, 'generation': state['generation'],
        'display_id': state['display_id'], 'pid': state['pid'], 'verified_host_monotonic': time.monotonic(),
        'helper_dex_sha256': DEX_SHA, 'original_live_policy_still_required': True}


def input_admission(state, outer_display):
    require_product(state)
    need(type(outer_display) is int and outer_display == state.get('display_id') and outer_display > 1,
         'main/cover/unknown display input forbidden')
    value = state.get('ordinary_activation_live_verified')
    need(type(value) is dict and value.get('helper_dex_sha256') == DEX_SHA
         and value.get('generation') == state.get('generation') and value.get('display_id') == outer_display
         and value.get('pid') == state.get('pid') and value.get('original_live_policy_still_required') is True,
         'input lacks the same helper activation plus current original policy')
    # Original reviewed-frame, one-use token and final1.5-second AX gates stay
    # in the unchanged input transaction; no timing allowance is added here.
