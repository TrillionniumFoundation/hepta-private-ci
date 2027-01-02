"""Read-only evidence for the App's explicit-profile v2 90-second homepage run.

This module never starts a target App, sends a broker RPC, restores a serialized
capability, supplies a cleanup nonce, or treats the outer controller as the
inner resource owner. Its optional collector uses only registered private-file
and OS reads through the original locked Phone transport. Import performs no I/O.
"""
import base64
import hashlib
import io
import json
import re
import shlex
import stat
import struct
import time
from pathlib import Path

SCHEMA = 'hepta.ordinary-explicit-readonly-consumer.v1'
BUTTON = '查看所选应用后台首页'
PKG = 'org.trillionnium.hepta.local'
OWNER_UID = 10481
USER_ID = 10
JOURNAL = 'files/explicit-readonly.active.v2.json'
PREFERENCE = 'files/explicit-profile-choice.v2.json'
TASK_ROOT = 'files/explicit-readonly-v2'
TASK_FILES = {'RESULT.json':196608, 'final-journal.json':196608,
              'initial-view.json':524288, 'initial-view.png':8388608,
              'broker-output.txt':2097152, 'cleanup.key':64}
HASH = r'[0-9a-f]{64}'
TASK = r'[0-9a-f]{32}'
UUID = r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
# Exact ProfileTarget.supportsPackage legacy exclusions, not an app allowlist.
LEGACY = {'ctrip.android.view', 'com.xiaomi.shop', 'com.motorola.stylus'}
EXCLUDED = LEGACY | {PKG, 'com.android.shell', 'com.google.android.permissioncontroller',
                     'com.android.permissioncontroller', 'android'}
_NO = ('business_goal_verified', 'model_inference_performed')
_MAX_INT = 2147483647


def need(ok, message):
    if not ok:
        raise ValueError('EXPLICIT_READONLY: ' + message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def same_json(left, right):
    return json.dumps(left,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False) == \
           json.dumps(right,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)


def keys(value, names):
    need(type(value) is dict and set(value) == set(names.split()), 'exact fields: ' + names)


def integer(value, minimum=0, maximum=9223372036854775807):
    need(type(value) is int and minimum <= value <= maximum, 'bounded integer required')
    return value


def match(value, pattern):
    need(type(value) is str and re.fullmatch(pattern, value) is not None, 'canonical identity required')
    return value


def boolean(value):
    need(type(value) is bool, 'actual JSON boolean required')
    return value


def strict_json(raw, maximum=196608):
    need(type(raw) is bytes and 0 < len(raw) <= maximum, 'complete bounded JSON bytes required')
    def pairs(items):
        out = {}
        for key, value in items:
            need(key not in out, 'duplicate JSON field')
            out[key] = value
        return out
    def nonfinite(value):
        raise ValueError('EXPLICIT_READONLY: nonfinite JSON number')
    result = json.loads(raw.decode('utf-8', 'strict'), object_pairs_hook=pairs,
                        parse_constant=nonfinite)
    need(type(result) is dict, 'JSON object required')
    return result


def mutf(text):
    need(type(text) is str and '\x00' not in text, 'wire string required')
    raw = bytearray()
    units = text.encode('utf-16-be', 'strict')
    for index in range(0, len(units), 2):
        code = int.from_bytes(units[index:index+2], 'big')
        if 1 <= code <= 127:
            raw.append(code)
        elif code <= 2047:
            raw.extend((192 | code >> 6, 128 | code & 63))
        else:
            raw.extend((224 | code >> 12, 128 | (code >> 6) & 63, 128 | code & 63))
    need(len(raw) <= 32767, 'wire string exceeds bound')
    return struct.pack('>H', len(raw)) + raw


class Wire:
    """Decode the actual Java canonical wire. Returned values carry no authority."""
    def __init__(self, encoded, maximum=16384):
        match(encoded, r'[A-Za-z0-9_-]+')
        need(len(encoded) <= maximum and len(encoded) % 4 != 1, 'wire bound')
        self.raw = base64.b64decode(encoded + '=' * ((-len(encoded)) % 4),
                                    altchars=b'-_', validate=True)
        need(base64.urlsafe_b64encode(self.raw).rstrip(b'=').decode() == encoded, 'noncanonical wire')
        self.pos = 0

    def number(self, width):
        need(self.pos + width <= len(self.raw), 'truncated wire')
        value = int.from_bytes(self.raw[self.pos:self.pos+width], 'big', signed=True)
        self.pos += width
        return value

    def text(self):
        length = self.number(2)
        need(0 <= length <= 32767 and self.pos + length <= len(self.raw), 'truncated wire text')
        raw = self.raw[self.pos:self.pos+length]
        self.pos += length
        value = raw.decode('utf-8', 'surrogatepass').encode('utf-16-be', 'surrogatepass').decode('utf-16-be')
        need(mutf(value)[2:] == raw, 'noncanonical modified UTF-8')
        return value

    def end(self):
        need(self.pos == len(self.raw), 'trailing wire data')


def profile_prefix(reader, schema):
    need(reader.text() == schema, 'legacy or wrong wire domain')
    value = {'user_id':reader.number(4), 'user_serial':reader.number(8),
             'parent_user_id':reader.number(4), 'user_type':reader.text(),
             'full_uid':reader.number(4), 'package':reader.text(),
             'component':reader.text(), 'version_code':reader.number(8)}
    need(value['user_id'] == USER_ID and value['user_serial'] > 0 and value['parent_user_id'] == 0
         and value['user_type'] == 'android.os.usertype.profile.MANAGED'
         and value['full_uid'] // 100000 == USER_ID and 10000 <= value['full_uid'] % 100000 < 90000,
         'selected installation is not the exact managed-profile full UID')
    package = match(value['package'], r'[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+')
    need(len(package) <= 255 and package not in EXCLUDED, 'legacy/system package excluded')
    need(value['component'].startswith(package + '/') and len(value['component']) <= 512,
         'launcher component differs')
    match(value['component'][len(package)+1:], r'[A-Za-z_$][A-Za-z0-9_.$]*')
    integer(value['version_code'], 1)
    return value


def _installation_identity(encoded, schema):
    reader = Wire(encoded)
    value = profile_prefix(reader, schema)
    count = integer(reader.number(4), 1, 32)
    apks = []
    for _ in range(count):
        key, digest = reader.text(), reader.text()
        need(key == 'base' or re.fullmatch(r'split:[A-Za-z0-9_.-]{1,128}', key), 'APK split identity')
        match(digest, HASH)
        apks.append((key, digest))
    need(apks == sorted(apks) and len({a[0] for a in apks}) == count and 'base' in dict(apks),
         'canonical distinct base/split APK identities required')
    count = integer(reader.number(4), 1, 4)
    signers = [match(reader.text(), HASH) for _ in range(count)]
    need(signers == sorted(set(signers)), 'canonical signer set required')
    reader.end()
    value.update(target_wire=encoded, target_sha256=sha(reader.raw), apk_hashes=dict(apks),
                 signer_sha256=signers,
                 apk_set_sha256=sha(''.join(k+'\t'+v+'\n' for k,v in apks).encode()))
    return value



def target_identity(encoded):
    return _installation_identity(encoded, 'hepta.explicit-profile-target.v2')


def contacts_plan(value, target):
    keys(value, 'schema mapping selected_target_wire selected_target_sha256 observed_component_wire '
                'observed_component_sha256 plan_sha256 component_is_launcher input_allowed calls_allowed grants_action_authority')
    need(value['schema'] == 'hepta.contacts-readonly-launch-plan.v1'
         and value['mapping'] == 'contacts-to-dialer-main.readonly.v1'
         and target['package'] == 'com.android.contacts'
         and target['component'] == 'com.android.contacts/com.prc.activities.ToDialerActivity'
         and value['selected_target_wire'] == target['target_wire']
         and value['selected_target_sha256'] == target['target_sha256']
         and all(value[k] is False for k in ('component_is_launcher','input_allowed','calls_allowed','grants_action_authority')),
         'Contacts readonly declaration domain')
    logical = _installation_identity(value['observed_component_wire'], 'hepta.contacts-readonly-component.v1')
    need(logical['package'] == 'com.android.dialer'
         and logical['component'] == 'com.android.dialer/com.android.dialer.main.impl.MainActivity'
         and all(logical[k] == target[k] for k in ('user_id','user_serial','parent_user_id','user_type'))
         and logical['full_uid'] != target['full_uid']
         and value['observed_component_sha256'] == logical['target_sha256']
         and value['plan_sha256'] == sha(('hepta.contacts-readonly-launch-plan.v1\n'
              'contacts-to-dialer-main.readonly.v1\n'+target['target_wire']+'\n'+logical['target_wire']).encode()),
         'Contacts declared installed component differs')
    return logical


def journal_plan(journal, target):
    response = journal.get('last_response')
    if type(response) is dict and 'readonly_launch_plan' in response:
        value = response['readonly_launch_plan']
        return value, contacts_plan(value,target)
    return None, target


def preference(raw):
    value = strict_json(raw, 32768)
    keys(value, 'schema capability choice_wire target_wire target_sha256')
    need(value['schema'] == 'hepta.explicit-profile-preference.v2'
         and value['capability'] == 'readonly_home.v1', 'ordinary explicit selection required')
    target = target_identity(value['target_wire'])
    need(value['target_sha256'] == target['target_sha256'], 'target digest differs')
    reader = Wire(value['choice_wire'])
    choice = profile_prefix(reader, 'hepta.explicit-profile-choice.v2')
    label = reader.text()
    reader.end()
    need(0 < len(label.encode('utf-16-be')) // 2 <= 200
         and not any(ord(c) < 32 or ord(c) == 127 for c in label), 'choice label differs')
    need(all(choice[k] == target[k] for k in choice), 'choice/installation mismatch')
    return dict(target, choice_wire=value['choice_wire'], label=label, preference_sha256=sha(raw))


JOURNAL_KEYS = ('schema capability task_id generation owner_uid boot_count created_elapsed_ms '
                'expires_elapsed_ms choice_wire target_wire target_sha256 scope_wire scope_sha256 '
                'state spawn_attempted launch_attempted display_id last_response retained_nonce_sha256')


def lease(raw, intent, now_ms):
    value = strict_json(raw)
    keys(value, JOURNAL_KEYS)
    need(value['schema'] == 'hepta.explicit-readonly-session.v2'
         and value['capability'] == 'readonly_home.v1', 'original v2 lease required')
    task = match(value['task_id'], TASK)
    match(value['generation'], UUID)
    need(task not in intent['baseline_tasks'] and value['owner_uid'] == OWNER_UID
         and value['boot_count'] == intent['boot_count'], 'task is historical or belongs to another owner/boot')
    integer(value['boot_count'], 0, _MAX_INT)
    created = integer(value['created_elapsed_ms'])
    expires = integer(value['expires_elapsed_ms'])
    need(expires == created + 90000 and intent['prepared_elapsed_ms'] <= created
         <= min(now_ms, intent['prepared_elapsed_ms'] + 90000), 'original 90-second lease interval differs')
    for name in ('choice_wire', 'target_wire', 'target_sha256'):
        need(value[name] == intent['selection'][name], 'original selected target changed: ' + name)
    match(value['retained_nonce_sha256'], HASH)
    need(value['state'] in ('RESERVED','STARTING','ACTIVE','CLOSING','CLEANUP_UNKNOWN','RELEASED'),
         'lease state differs')
    display = integer(value['display_id'], -1, _MAX_INT)
    need(display == -1 or display > 1 and display != intent['outer_display_id'], 'inner display is physical or outer')
    spawned, launched = boolean(value['spawn_attempted']), boolean(value['launch_attempted'])
    need(not launched or spawned and display > 1, 'launch order differs')
    reader = Wire(value['scope_wire'])
    need(reader.text() == 'hepta.public-own-group.scope.v1', 'scope wire domain')
    scope = dict(task_id=reader.text(), owner_sha256=reader.text(), generation=reader.text(),
                 target_sha256=reader.text(), owner_uid=reader.number(4), user_id=reader.number(4),
                 boot_count=reader.number(4), created_elapsed_ms=reader.number(8),
                 expires_elapsed_ms=reader.number(8))
    reader.end()
    need(scope == dict(task_id=task,
         owner_sha256=sha(('hepta.explicit.readonly.home.v2\n'+value['choice_wire']).encode()),
         generation=value['generation'], target_sha256=value['target_sha256'], owner_uid=OWNER_UID,
         user_id=USER_ID, boot_count=value['boot_count'], created_elapsed_ms=created, expires_elapsed_ms=expires)
         and value['scope_sha256'] == sha(reader.raw), 'original scope tuple or digest differs')
    response = value['last_response']
    need(response is None or type(response) is dict, 'lease response type')
    if response is not None:
        need(response.get('version') == 5 and type(response.get('version')) is int
             and response.get('generation') == value['generation']
             and response.get('profile_target_wire') == value['target_wire']
             and response.get('display_scope_sha256') == value['scope_sha256']
             and (display == -1 or response.get('display_id') == display), 'original response binding differs')
    declared, _ = journal_plan(value,intent['selection'])
    bound = intent.get('bound')
    if bound:
        for name in ('task_id','generation','scope_sha256','retained_nonce_sha256','created_elapsed_ms','expires_elapsed_ms'):
            need(value[name] == bound[name], 'previously bound identity changed: ' + name)
        need(bound['display_id'] == -1 or value['display_id'] == bound['display_id'], 'bound display changed')
    if bound and 'readonly_launch_plan_sha256' in bound:
        need(declared is not None and declared['plan_sha256'] == bound['readonly_launch_plan_sha256'], 'bound Contacts plan changed')
    return value


def window_proof(value, journal, target):
    keys(value, 'schema source generation target_identity_sha256 proof_id task_token_id display_id window_id '
                'task_id parent_task_id user_id user_serial full_uid observed_elapsed_ms expires_elapsed_ms '
                'proof_sha256 serialized_token_is_authority grants_action_authority')
    need(value['schema'] == 'hepta.profile-window-ownership.v1'
         and value['source'] == 'observed_accessibility_task_id_and_fresh_privileged_leaf'
         and value['generation'] == journal['generation']
         and value['target_identity_sha256'] == target['target_sha256']
         and value['display_id'] == journal['display_id'] > 1
         and value['serialized_token_is_authority'] is False and value['grants_action_authority'] is False,
         'window provenance/authority differs')
    for name in ('proof_id','task_token_id'):
        match(value[name], UUID)
    for name in ('user_id','user_serial','full_uid'):
        need(type(value[name]) is int and value[name] == target[name], 'window target identity')
    integer(value['window_id'], 0, _MAX_INT)
    integer(value['task_id'], 1, _MAX_INT)
    integer(value['parent_task_id'], 1, _MAX_INT)
    need(value['task_id'] != value['parent_task_id'], 'leaf/root collapsed')
    observed, expires = integer(value['observed_elapsed_ms']), integer(value['expires_elapsed_ms'])
    need(journal['created_elapsed_ms'] <= observed < expires <= journal['expires_elapsed_ms']
         and expires - observed <= 10000, 'window original currentness interval')
    raw = b''.join(mutf(value[k]) for k in
                   ('schema','generation','target_identity_sha256','proof_id','task_token_id'))
    raw += struct.pack('>iiiii', *(value[k] for k in
                       ('display_id','window_id','task_id','parent_task_id','user_id')))
    raw += struct.pack('>qiqq', value['user_serial'],value['full_uid'],observed,expires)
    need(value['proof_sha256'] == sha(raw), 'window proof digest differs')
    return value

def contacts_window_proof(value, journal, target):
    declared, logical = journal_plan(journal, target)
    need(declared is not None, 'Contacts window requires original declared plan')
    if type(value) is dict and value.get('schema') == 'hepta.profile-window-ownership.v1':
        return window_proof(value, journal, logical)
    keys(value, 'schema source generation target_identity_sha256 proof_id task_token_id display_id window_id '
                'task_id parent_task_id user_id user_serial full_uid observed_elapsed_ms expires_elapsed_ms '
                'proof_sha256 serialized_token_is_authority grants_action_authority '
                'member_role anchor_root_task_id anchor_root_token_id readonly_plan_sha256 display_scope_sha256')
    need(value['schema'] == 'hepta.contacts-readonly-window-ownership.v1'
         and value['source'] == 'observed_accessibility_task_id_and_fresh_declared_logical_root'
         and value['generation'] == journal['generation']
         and value['target_identity_sha256'] == logical['target_sha256']
         and type(value['display_id']) is int and value['display_id'] == journal['display_id'] > 1
         and value['member_role'] == 'DECLARED_LOGICAL_ROOT'
         and type(value['parent_task_id']) is int and value['parent_task_id'] == -1
         and value['readonly_plan_sha256'] == declared['plan_sha256']
         and value['display_scope_sha256'] == journal['scope_sha256']
         and value['serialized_token_is_authority'] is False and value['grants_action_authority'] is False,
         'Contacts logical root window provenance differs')
    for name in ('proof_id', 'task_token_id', 'anchor_root_token_id'):
        match(value[name], UUID)
    for name in ('readonly_plan_sha256', 'display_scope_sha256'):
        match(value[name], r'[0-9a-f]{64}')
    for name in ('user_id','user_serial','full_uid'):
        need(type(value[name]) is int and value[name] == logical[name], 'Contacts window installed identity')
    integer(value['window_id'], 0, _MAX_INT)
    task = integer(value['task_id'], 1, _MAX_INT)
    anchor = integer(value['anchor_root_task_id'], 1, _MAX_INT)
    need(task != anchor and value['task_token_id'] != value['anchor_root_token_id'],
         'Contacts root roles collapsed')
    observed, expires = integer(value['observed_elapsed_ms']), integer(value['expires_elapsed_ms'])
    need(journal['created_elapsed_ms'] <= observed < expires <= journal['expires_elapsed_ms']
         and expires - observed <= 10000, 'Contacts window original lifetime')
    raw = b''.join(mutf(value[k]) for k in
                   ('schema','generation','target_identity_sha256','proof_id','task_token_id'))
    raw += struct.pack('>iiiii', *(value[k] for k in
                       ('display_id','window_id','task_id','parent_task_id','user_id')))
    raw += struct.pack('>qiqq', value['user_serial'],value['full_uid'],observed,expires)
    raw += mutf(value['member_role']) + struct.pack('>i', anchor)
    raw += b''.join(mutf(value[k]) for k in ('anchor_root_token_id','readonly_plan_sha256','display_scope_sha256'))
    need(value['proof_sha256'] == sha(raw), 'Contacts window canonical digest differs')
    return value



def initial_view(raw, png, journal, target):
    value = strict_json(raw, 524288)
    declared, observed = journal_plan(journal,target)
    keys(value, 'schema task_id generation target_sha256 display_id window_id task_id_android '
                'started_elapsed_ms capture_callback_elapsed_ms finished_elapsed_ms window_before window_after '
                'image_file image_sha256 image_bytes width height nodes ax_complete ax_partial_reason '
                'image_captured physical_input_count model_inference_performed grants_action_authority '
                'business_goal_verified home_semantics_verified' +
                (' readonly_launch_plan observed_component_sha256' if declared is not None else ''))
    need(value['schema'] == 'hepta.explicit-readonly-initial-view.v2'
         and all(value[k] == journal[k] for k in ('task_id','generation','target_sha256','display_id')),
         'initial capture belongs to another original run')
    need(value['image_captured'] is True and value['physical_input_count'] == 0
         and type(value['physical_input_count']) is int
         and all(value[k] is False for k in _NO + ('grants_action_authority','home_semantics_verified')),
         'read-only capture authority flags differ')
    started, callback, finished = (integer(value[k]) for k in
             ('started_elapsed_ms','capture_callback_elapsed_ms','finished_elapsed_ms'))
    need(journal['created_elapsed_ms'] <= started <= callback <= finished
         < min(journal['expires_elapsed_ms'], started + 15000), 'original capture clock differs')
    if declared is not None:
        need(same_json(value['readonly_launch_plan'],declared)
             and value['observed_component_sha256'] == observed['target_sha256'], 'captured declared component changed')
    first = contacts_window_proof(value['window_before'], journal, target) if declared is not None else window_proof(value['window_before'], journal, observed)
    last = contacts_window_proof(value['window_after'], journal, target) if declared is not None else window_proof(value['window_after'], journal, observed)
    if declared is not None:
        need(first['schema'] == last['schema'] and all(first.get(k) == last.get(k) for k in
             ('member_role','anchor_root_task_id','anchor_root_token_id','readonly_plan_sha256','display_scope_sha256')),
             'Contacts capture root domain changed')
    for name in ('display_id','window_id','task_id','parent_task_id','task_token_id'):
        need(first[name] == last[name], 'capture ownership changed')
    need(value['window_id'] == first['window_id'] and value['task_id_android'] == first['task_id']
         and started <= first['observed_elapsed_ms'] <= callback <= last['observed_elapsed_ms'] <= finished
         and first['observed_elapsed_ms'] < first['expires_elapsed_ms']
         and last['observed_elapsed_ms'] < last['expires_elapsed_ms'],
         'capture is not bracketed by its two actual window proofs')
    need(value['image_file'] == 'initial-view.png' and type(png) is bytes and 0 < len(png) <= 8388608
         and value['image_bytes'] == len(png) and type(value['image_bytes']) is int
         and value['image_sha256'] == sha(png), 'complete original PNG differs')
    width, height = integer(value['width'],1,16000000), integer(value['height'],1,16000000)
    need(width*height <= 16000000 and png.startswith(b'\x89PNG\r\n\x1a\n'), 'PNG geometry or format')
    from PIL import Image
    with Image.open(io.BytesIO(png)) as image:
        need(image.format == 'PNG' and image.size == (width,height), 'PNG/header dimensions differ')
        image.verify()
    with Image.open(io.BytesIO(png)) as image:
        image.load()
    nodes = value['nodes']
    need(type(nodes) is list and len(nodes) <= 256, 'bounded original AX nodes required')
    for node in nodes:
        keys(node, 'text description class visible bounds')
        for name, limit in (('text',300),('description',300),('class',160)):
            need(type(node[name]) is str and len(node[name].encode('utf-16-be','surrogatepass'))//2 <= limit,
                 'AX producer string bound differs')
        boolean(node['visible'])
        need(type(node['bounds']) is list and len(node['bounds']) == 4
             and all(type(v) is int and -2147483648 <= v <= _MAX_INT for v in node['bounds']),
             'AX rectangle type differs')
    complete = boolean(value['ax_complete'])
    need((complete and value['ax_partial_reason'] is None) or
         (not complete and value['ax_partial_reason'] in
          ('bounded_read_exhausted','node_refresh_unavailable','child_unavailable')), 'AX completeness reason differs')
    return value


def recorded_affinity(value, target, row):
    alias = value.get('schema') == 'hepta.resolved-launch-alias-affinity.v1'
    fields = 'schema target_sha256 apk_set_sha256 full_uid component activity_info_task_affinity resolved_task_affinity serialized_value_grants_authority'
    keys(value, fields + (' real_activity_component' if alias else ''))
    need(alias or value['schema'] == 'hepta.resolved-launch-affinity.v1', 'resolved affinity schema')
    need(value['target_sha256'] == target['target_sha256'] and value['apk_set_sha256'] == target['apk_set_sha256']
         and value['full_uid'] == target['full_uid'] and type(value['full_uid']) is int
         and value['component'] == target['component'] and value['serialized_value_grants_authority'] is False,
         'resolved affinity identity')
    declared = value['activity_info_task_affinity']
    need(type(declared) is str and 0 < len(declared) <= 512, 'declared affinity bound')
    prefix = str(target['full_uid']) + ':'
    suffix = declared[len(prefix):] if declared.startswith(prefix) else declared
    match(suffix, r'[A-Za-z_.$][A-Za-z0-9_.$]*(?::[A-Za-z_.$][A-Za-z0-9_.$]*)*')
    need(prefix+suffix == value['resolved_task_affinity'] == row['affinity'], 'normalized affinity differs')
    real = value.get('real_activity_component', target['component'])
    if alias:
        need(type(real) is str and real.startswith(target['package']+'/') and len(real) <= 512
             and real != target['component'], 'resolved launch alias differs')
        match(real[len(target['package'])+1:], r'[A-Za-z_$][A-Za-z0-9_.$]*')
    need(row['base_component'] == target['component'] and row['activity_component'] == real,
         'original alias/activity component pair differs')


def preserved_rows(values, target, baseline, owned, display):
    need(type(values) is list and 0 < len(values) <= 32, 'bounded preserved dormant records required')
    out, tokens = {}, set()
    fields = ('task_id task_token user_id full_uid root_task_id last_display_id label label_affinity affinity '
              'root_affinity base_component activity_component intent_flags activities last_active_time '
              'inactive_seconds visible_recent visible_has_task stable_body_sha256')
    for row in values:
        keys(row, fields + (' resolved_launch_affinity' if 'resolved_launch_affinity' in row else ''))
        task = integer(row['task_id'], 1, _MAX_INT)
        where = integer(row['last_display_id'], 2, _MAX_INT)
        token = match(row['task_token'], r'[0-9a-f]{1,32}')
        need(task in baseline and task not in owned and task not in out and token not in tokens
             and row['root_task_id'] == task and type(row['root_task_id']) is int and where != display
             and row['user_id'] == target['user_id'] and type(row['user_id']) is int
             and row['full_uid'] == target['full_uid'] and type(row['full_uid']) is int
             and row['base_component'] == target['component'] and row['intent_flags'] == '18000000'
             and row['activities'] == '[]' and row['visible_recent'] is False and row['visible_has_task'] is None,
             'preserved dormant task identity differs')
        affinity = row['affinity']
        need(type(affinity) is str and affinity == row['label_affinity'], 'preserved affinity differs')
        if 'resolved_launch_affinity' in row:
            recorded_affinity(row['resolved_launch_affinity'], target, row)
        else:
            prefix = str(target['full_uid'])+':'
            need(row['activity_component'] == target['component'] and affinity.startswith(prefix)
                 and re.fullmatch(r'[A-Za-z0-9_.$]+', affinity[len(prefix):]), 'preserved task affinity')
        label = row['label']
        need(type(label) is str and len(label.encode('utf-16-be','strict'))//2 <= 1024
             and re.fullmatch(r'Task\{'+token+r' #'+str(task)+r' [^{}\r\n]+\}',label)
             and re.search(r'(?:^| )A='+re.escape(affinity)+r'(?: |\})',label)
             and type(row['root_affinity']) is str and len(row['root_affinity'].encode('utf-16-be','strict'))//2 <= 1024,
             'preserved task label membership')
        integer(row['last_active_time'])
        integer(row['inactive_seconds'])
        match(row['stable_body_sha256'], HASH)
        out[task], tokens = row, tokens | {token}
    return out


def distinct_ids(values):
    need(type(values) is list and len(values) <= 512, 'bounded original task IDs required')
    ids = [integer(v,1,_MAX_INT) for v in values]
    need(len(set(ids)) == len(ids), 'duplicate original task IDs')
    return set(ids)


def selected_unassigned_launch(value, target):
    """Recorded current PM vector for the explicit readonly domain; no authority."""
    keys(value, 'schema target_sha256 apk_set_sha256 user_id full_uid component source_dir '
                'resolved_task_affinity launch_mode document_launch_mode alias capability '
                'new_task_multiple_task_flags serialized_value_grants_authority')
    need(target['package'] not in EXCLUDED and target['package'] != 'com.android.contacts'
         and target['user_id'] == USER_ID
         and value['schema'] == 'hepta.selected-unassigned-launch-activity.v1'
         and value['target_sha256'] == target['target_sha256']
         and value['apk_set_sha256'] == target['apk_set_sha256']
         and integer(value['user_id']) == target['user_id']
         and integer(value['full_uid'], 1, _MAX_INT) == target['full_uid']
         and value['component'] == target['component'],
         'selected unassigned recorded launch identity differs')
    source = value['source_dir']
    need(type(source) is str and source.startswith('/')
         and len(source.encode('utf-16-be', 'strict'))//2 <= 4096
         and value['resolved_task_affinity'] == str(target['full_uid'])+':'+target['package']
         and integer(value['launch_mode'], 0, 1) in (0, 1)
         and integer(value['document_launch_mode'], 0, 0) == 0
         and value['alias'] is False and value['capability'] == 'readonly_home.v1'
         and integer(value['new_task_multiple_task_flags']) == 0x18000000
         and value['serialized_value_grants_authority'] is False,
         'selected unassigned current launch mode or capability differs')


def selected_unassigned_rows(values, target, baseline, owned, display):
    """Exact separate 20-field domain; old dormant rows are not reclassified."""
    need(type(values) is list and 0 < len(values) <= 32
         and type(display) is int and (display == -1 or display > 1),
         'bounded selected unassigned records required')
    fields = ('task_id task_token user_id full_uid root_task_id last_display_id label label_affinity affinity '
              'root_affinity base_component activity_component intent_flags activities last_active_time '
              'inactive_seconds visible_recent visible_has_task stable_body_sha256 resolved_launch_affinity')
    out, tokens = {}, set()
    affinity = str(target['full_uid'])+':'+target['package']
    for row in values:
        keys(row, fields)
        task = integer(row['task_id'], 1, _MAX_INT)
        token = match(row['task_token'], r'[0-9a-f]{1,32}')
        need(task in baseline and task not in owned and task not in out and token not in tokens
             and integer(row['root_task_id'], 1, _MAX_INT) == task
             and integer(row['last_display_id'], -1, -1) == -1
             and integer(row['user_id']) == target['user_id']
             and integer(row['full_uid'], 1, _MAX_INT) == target['full_uid']
             and row['base_component'] == target['component']
             and row['activity_component'] == target['component']
             and row['intent_flags'] == '10200000' and row['activities'] == '[]'
             and row['visible_recent'] is False and row['visible_has_task'] is None
             and row['affinity'] == affinity == row['label_affinity']
             and row['label'] == 'Task{'+token+' #'+str(task)+' type=undefined A='+affinity+'}',
             'selected unassigned full record identity differs')
        need(type(row['root_affinity']) is str
             and len(row['root_affinity'].encode('utf-16-be', 'strict'))//2 <= 1024,
             'selected unassigned root affinity bound differs')
        integer(row['last_active_time'])
        integer(row['inactive_seconds'])
        match(row['stable_body_sha256'], HASH)
        resolved = row['resolved_launch_affinity']
        need(type(resolved) is dict and resolved.get('schema') == 'hepta.resolved-launch-affinity.v1',
             'selected unassigned launch alias is forbidden')
        recorded_affinity(resolved, target, row)
        out[task], tokens = row, tokens | {token}
    return out


def selected_unassigned_history_custody(history, response, target, journal, owned, now_ms):
    """Validate original normal-close evidence; serialized history grants no action."""
    keys(history, 'schema target_sha256 foreign_dormant_history_preserved history_refusal_latched history_refusal_reason '
                  'baseline_elapsed_ms current_elapsed_ms baseline_raw_sha256 current_raw_sha256 nonowned_history_sha256 '
                  'baseline_task_ids owned_task_ids owned_target_absent serialized_task_ids_grant_authority '
                  'history_preservation_scope physical_history_frozen unrelated_physical_history_changes_observed '
                  'protected_history_sha256 current_protected_history_sha256 nonphysical_history_preserved '
                  'recents_presentation_changes_observed target_full_uid target_user_id '
                  'preserved_selected_unassigned_records current_preserved_selected_unassigned_records '
                  'selected_unassigned_launch_activity target_recents_absent serialized_history_grants_admission')
    need(history['schema'] == 'hepta.public-profile-selected-unassigned-history.v1'
         and history['target_sha256'] == journal['target_sha256'] == target['target_sha256']
         and integer(history['target_full_uid'], 1, _MAX_INT) == target['full_uid']
         and integer(history['target_user_id']) == target['user_id']
         and history['target_recents_absent'] is False
         and history['serialized_history_grants_admission'] is False
         and history['history_refusal_latched'] is False and history['history_refusal_reason'] is None
         and history['owned_target_absent'] is True
         and history['serialized_task_ids_grant_authority'] is False,
         'selected unassigned original custody is incomplete or outside its domain')
    before = integer(history['baseline_elapsed_ms'])
    after = integer(history['current_elapsed_ms'])
    need(journal['created_elapsed_ms'] <= before <= after <= now_ms,
         'selected unassigned original history clock differs')
    for name in ('baseline_raw_sha256', 'current_raw_sha256', 'nonowned_history_sha256', 'protected_history_sha256'):
        match(history[name], HASH)
    baseline = distinct_ids(history['baseline_task_ids'])
    need(distinct_ids(history['owned_task_ids']) == owned and not baseline.intersection(owned),
         'selected unassigned baseline and original owned IDs differ')
    changed = boolean(history['unrelated_physical_history_changes_observed'])
    presented = boolean(history['recents_presentation_changes_observed'])
    need(history['history_preservation_scope'] == 'nonphysical_and_unresolved_recents'
         and history['physical_history_frozen'] is False
         and history['nonphysical_history_preserved'] is True
         and history['foreign_dormant_history_preserved'] is (not (changed or presented))
         and history['protected_history_sha256'] == history['current_protected_history_sha256'],
         'selected unassigned protected history changed')
    selected_unassigned_launch(history['selected_unassigned_launch_activity'], target)
    first = selected_unassigned_rows(history['preserved_selected_unassigned_records'],
                                    target, baseline, owned, journal['display_id'])
    last = selected_unassigned_rows(history['current_preserved_selected_unassigned_records'],
                                   target, baseline, owned, journal['display_id'])
    need(set(first) == set(last), 'selected unassigned preserved membership changed')
    budget = (after-before)//1000+2
    for task in first:
        a, b = dict(first[task]), dict(last[task])
        old_age, new_age = a.pop('inactive_seconds'), b.pop('inactive_seconds')
        need(old_age <= new_age <= old_age+budget and a == b,
             'selected unassigned preserved facts changed')
    need(response['profile_cleanup']['schema'] == 'hepta.profile-task-cleanup.v1'
         and response['profile_cleanup']['recents_absence_scope'] ==
         'owned_target_only_with_preserved_selected_unassigned_history',
         'selected unassigned normal close scope differs')
    return baseline


def history_custody(history, response, target, journal, owned, now_ms):
    if type(history) is dict and history.get('schema') == 'hepta.public-profile-selected-unassigned-history.v1':
        return selected_unassigned_history_custody(history, response, target, journal, owned, now_ms)
    common = ('schema target_sha256 foreign_dormant_history_preserved history_refusal_latched history_refusal_reason '
              'baseline_elapsed_ms current_elapsed_ms baseline_raw_sha256 current_raw_sha256 nonowned_history_sha256 '
              'baseline_task_ids owned_task_ids owned_target_absent serialized_task_ids_grant_authority')
    version = history.get('schema')
    modern = version in ('hepta.public-profile-history-custody.v2','hepta.public-profile-history-custody.v3')
    v3 = version == 'hepta.public-profile-history-custody.v3'
    need(modern or version == 'hepta.public-profile-history-custody.v1', 'original history custody schema')
    extra = ('history_preservation_scope physical_history_frozen unrelated_physical_history_changes_observed '
             'protected_history_sha256 current_protected_history_sha256 nonphysical_history_preserved '
             'recents_presentation_changes_observed') if modern else ''
    if v3:
        extra += (' target_full_uid target_user_id preserved_target_dormant_records '
                  'current_preserved_target_dormant_records target_recents_absent serialized_history_grants_admission')
    keys(history, common+' '+extra)
    need(history['target_sha256'] == journal['target_sha256']
         and history['history_refusal_latched'] is False and history['history_refusal_reason'] is None
         and history['owned_target_absent'] is True and history['serialized_task_ids_grant_authority'] is False,
         'original history retained or unknown')
    before = integer(history['baseline_elapsed_ms'])
    after = integer(history['current_elapsed_ms'])
    need(journal['created_elapsed_ms'] <= before <= after <= now_ms, 'history clock binding')
    for name in ('baseline_raw_sha256','current_raw_sha256','nonowned_history_sha256'):
        match(history[name], HASH)
    baseline = distinct_ids(history['baseline_task_ids'])
    need(distinct_ids(history['owned_task_ids']) == owned and not baseline.intersection(owned),
         'history/owned task set differs')
    scope = 'owned_target_only_with_foreign_history_preserved'
    if modern:
        scope = 'owned_target_only_with_unrelated_physical_history_audited'
        changed = boolean(history['unrelated_physical_history_changes_observed'])
        presented = boolean(history['recents_presentation_changes_observed'])
        need(history['history_preservation_scope'] == 'nonphysical_and_unresolved_recents'
             and history['physical_history_frozen'] is False
             and history['nonphysical_history_preserved'] is True
             and history['foreign_dormant_history_preserved'] is (not (changed or presented)),
             'unrelated physical history was frozen or preservation proof differs')
        match(history['protected_history_sha256'], HASH)
        need(history['protected_history_sha256'] == history['current_protected_history_sha256'],
             'protected nonphysical history changed')
    else:
        need(history['foreign_dormant_history_preserved'] is True, 'foreign history not preserved')
    if v3:
        scope = 'owned_target_only_with_preserved_target_dormant_history'
        need(history['target_full_uid'] == target['full_uid'] and type(history['target_full_uid']) is int
             and history['target_user_id'] == target['user_id'] and type(history['target_user_id']) is int
             and history['target_recents_absent'] is False
             and history['serialized_history_grants_admission'] is False, 'v3 target dormant history domain')
        first = preserved_rows(history['preserved_target_dormant_records'],target,baseline,owned,journal['display_id'])
        last = preserved_rows(history['current_preserved_target_dormant_records'],target,baseline,owned,journal['display_id'])
        need(set(first) == set(last), 'preserved dormant membership changed')
        budget = (after-before)//1000+2
        for task in first:
            a,b = dict(first[task]),dict(last[task])
            old_age,new_age = a.pop('inactive_seconds'),b.pop('inactive_seconds')
            need(old_age <= new_age <= old_age+budget and a == b, 'preserved dormant facts changed')
    if response['profile_cleanup']['schema'] in ('hepta.contacts-readonly-cleanup.v1','hepta.contacts-readonly-cleanup.v2'):
        need(version == 'hepta.public-profile-history-custody.v2', 'Contacts normal history domain')
        scope = 'declared_contacts_readonly_members_only_with_foreign_history_preserved'
    need(response['profile_cleanup']['recents_absence_scope'] == scope, 'recents absence scope differs')
    return baseline


def normal_cleanup_phase(phase, journal, history, now_ms):
    """Exact readonly close diagnostics; never cleanup authority."""
    keys(phase, 'schema original_task_reads_deadline_elapsed_ms '
                'bounded_convergence_deadline_elapsed_ms maximum_census_to_effect_age_ms '
                'read_convergence_activated failed last_sample_started_elapsed_ms '
                'leaf_effect_entered_elapsed_ms leaf_effect_returned_elapsed_ms '
                'root_effect_entered_elapsed_ms root_effect_returned_elapsed_ms '
                'display_effect_entered_elapsed_ms display_effect_returned_elapsed_ms '
                'business_admission_restored serialized_evidence_is_authority')
    need(phase['schema'] == 'hepta.profile-normal-cleanup-phase.v1'
         and integer(phase['maximum_census_to_effect_age_ms']) == 1500
         and phase['read_convergence_activated'] is True and phase['failed'] is False
         and phase['business_admission_restored'] is False
         and phase['serialized_evidence_is_authority'] is False,
         'readonly normal cleanup phase domain differs')
    original = integer(phase['original_task_reads_deadline_elapsed_ms'], 1400)
    began = original - 1400
    bound = integer(phase['bounded_convergence_deadline_elapsed_ms'], 1)
    sampled = integer(phase['last_sample_started_elapsed_ms'])
    observed = integer(history['current_elapsed_ms'])
    need(journal['created_elapsed_ms'] <= began <= sampled <= observed <= now_ms
         and began < bound <= began + 3000
         and original <= journal['expires_elapsed_ms']
         and bound <= journal['expires_elapsed_ms'] - 150
         and sampled < bound and observed < bound and observed - sampled < 1500,
         'readonly normal cleanup fixed bounds or last census differ')
    previous = -1
    for effect in ('leaf', 'root', 'display'):
        entered = integer(phase[effect+'_effect_entered_elapsed_ms'], -1)
        returned = integer(phase[effect+'_effect_returned_elapsed_ms'], -1)
        # The task proof precedes display.release; the original broker terminal
        # and independent two current-absence reads remain mandatory.
        if effect == 'display' and entered == returned == -1:
            continue
        limit = original if effect == 'leaf' else bound
        need(began <= entered <= returned < limit and returned <= observed
             and (previous < 0 or entered >= previous),
             'readonly normal cleanup effect order or deadline differs')
        previous = returned
    need(sampled >= phase['leaf_effect_returned_elapsed_ms'],
         'readonly normal cleanup convergence predates returned leaf')
    return phase



def contacts_cleanup(value, response, journal, target, now_ms, view):
    keys(value, 'schema generation display_id target_sha256 user_id user_serial full_uid cleanup_known '
                'live_tasks_absent recents_tasks_absent foreign_tasks_present identity_unknown readonly_launch_plan '
                'owned_tasks public_foreign_recent_history recents_absence_scope launch_root normal_cleanup_phase')
    declared, logical = journal_plan(journal,target)
    two_roots = value['schema'] == 'hepta.contacts-readonly-cleanup.v2'
    need(declared is not None and same_json(declared,value['readonly_launch_plan'])
         and same_json(declared,response.get('readonly_launch_plan'))
         and (value['schema'] == 'hepta.contacts-readonly-cleanup.v1' or two_roots)
         and all(value[k] == journal[k] for k in ('generation','display_id','target_sha256')),
         'Contacts original cleanup binding')
    for k in ('user_id','user_serial','full_uid'):
        need(type(value[k]) is int and value[k] == target[k], 'Contacts selected identity changed')
    need(all(value[k] is True for k in ('cleanup_known','live_tasks_absent','recents_tasks_absent'))
         and value['foreign_tasks_present'] is False and value['identity_unknown'] is False,
         'Contacts incomplete original cleanup')
    launch = value['launch_root']
    keys(launch, 'root_task_id registration_attempted registration_call_returned registration_server_readback '
                 'windowing_modes activity_types preexisting_task_reparented' +
                 (' anchor_root_token_id logical_root_proof cookie_handoff_observed' if two_roots else ''))
    root = integer(launch['root_task_id'],1,_MAX_INT)
    need(launch['registration_attempted'] is True and launch['registration_call_returned'] is True
         and launch['registration_server_readback'] is False and launch['preexisting_task_reparented'] is False
         and same_json(launch['windowing_modes'],[1]) and same_json(launch['activity_types'],[1]),
         'Contacts private launch root evidence')
    anchor_token = None
    if two_roots:
        anchor_token = match(launch['anchor_root_token_id'], UUID)
        need(launch['logical_root_proof'] == 'original_launch_cookie_with_complete_caller_and_current_two_root_census'
             and type(launch['cookie_handoff_observed']) is bool, 'Contacts complete two-root launch evidence')
    logical_roots = 0
    tasks = value['owned_tasks'];need(type(tasks) is list and 0 < len(tasks) <= 2, 'Contacts normal owned members required')
    leaves, tokens, uids = set(),set(),set()
    for row in tasks:
        keys(row, 'task_id parent_task_id task_token_id user_id user_serial full_uid member_target_sha256 component live_absent recents_absent' +
                  (' member_role anchor_root_task_id anchor_root_token_id' if two_roots else ''))
        leaf = integer(row['task_id'],1,_MAX_INT);token = match(row['task_token_id'],UUID)
        uid = integer(row['full_uid'],1,_MAX_INT)
        member = target if uid == target['full_uid'] else logical
        location = type(row['parent_task_id']) is int and row['parent_task_id'] == root
        if two_roots:
            is_logical = row['member_role'] == 'DECLARED_LOGICAL_ROOT'
            location = (type(row['parent_task_id']) is int and row['parent_task_id'] == -1 and uid == logical['full_uid']) if is_logical else (
                row['member_role'] == 'SELECTED_CHILD' and location and uid == target['full_uid'])
            if is_logical: logical_roots += 1
            need(type(row['anchor_root_task_id']) is int and row['anchor_root_task_id'] == root
                 and row['anchor_root_token_id'] == anchor_token and token != anchor_token, 'Contacts member anchor differs')
        need(uid == member['full_uid'] and uid not in uids and leaf != root and leaf not in leaves and token not in tokens
             and location
             and row['member_target_sha256'] == member['target_sha256'] and row['component'] == member['component']
             and all(type(row[k]) is int and row[k] == member[k] for k in ('user_id','user_serial'))
             and row['live_absent'] is True and row['recents_absent'] is True, 'Contacts actual member identity')
        leaves.add(leaf);tokens.add(token);uids.add(uid)
    need(not two_roots or logical_roots == 1, 'Contacts unique declared logical root required')
    if view is not None:
        proof = view['window_after']
        if two_roots:
            need(proof.get('schema') == 'hepta.contacts-readonly-window-ownership.v1'
                 and proof.get('anchor_root_task_id') == root and proof.get('anchor_root_token_id') == anchor_token
                 and proof.get('readonly_plan_sha256') == declared['plan_sha256']
                 and proof.get('display_scope_sha256') == journal['scope_sha256'], 'Contacts window/cleanup root domain differs')
        need(sum(all(row[k] == proof[k] for k in ('task_id','parent_task_id','task_token_id','full_uid','user_id','user_serial'))
                 and row['member_target_sha256'] == logical['target_sha256'] for row in tasks) == 1,
             'Contacts observed logical task not original cleanup member')
    owned = leaves | {root}
    history_custody(value['public_foreign_recent_history'],response,target,journal,owned,now_ms)
    contacts_close_phase(value['normal_cleanup_phase'],journal,value['public_foreign_recent_history'],leaves,now_ms)
    return sorted(owned)


def contacts_close_phase(p, journal, history, leaves, now_ms):
    keys(p, 'schema started_elapsed_ms first_effect_deadline_elapsed_ms fixed_total_deadline_elapsed_ms '
            'maximum_census_age_ms last_sample_started_elapsed_ms deadline_extended member_effects root_entered_elapsed_ms root_returned_elapsed_ms '
            'display_entered_elapsed_ms display_returned_elapsed_ms request_replayed grants_action_authority')
    start = integer(p['started_elapsed_ms']);first = integer(p['first_effect_deadline_elapsed_ms']);total = integer(p['fixed_total_deadline_elapsed_ms'])
    need(p['schema'] == 'hepta.contacts-readonly-close.v1' and journal['created_elapsed_ms'] <= start < journal['expires_elapsed_ms']
         and first == start+1400 and first <= total <= min(start+3000,journal['expires_elapsed_ms']-150)
         and integer(p['maximum_census_age_ms']) == 1500 and p['deadline_extended'] is False
         and p['request_replayed'] is False and p['grants_action_authority'] is False, 'Contacts fixed close deadline')
    seen = set();first_returned = last_returned = -1
    need(type(p['member_effects']) is list and len(p['member_effects']) == len(leaves), 'Contacts effects completeness')
    for row in p['member_effects']:
        keys(row, 'task_id entered_elapsed_ms returned_elapsed_ms')
        task = integer(row['task_id'],1,_MAX_INT);entered = integer(row['entered_elapsed_ms'],-1);returned = integer(row['returned_elapsed_ms'],-1)
        need(task in leaves and task not in seen, 'Contacts duplicate or foreign effect');seen.add(task)
        if entered == -1:
            need(returned == -1, 'Contacts unknown effect return');continue
        need(start <= entered <= returned < first and returned <= now_ms and (last_returned < 0 or entered >= last_returned),
             'Contacts leaf effect order or original bound')
        if first_returned < 0:first_returned = returned
        last_returned = returned
    need(seen == leaves, 'Contacts effect/member join')
    limit = first if first_returned < 0 else total
    re,rr,de,dr = (integer(p[k]) for k in ('root_entered_elapsed_ms','root_returned_elapsed_ms','display_entered_elapsed_ms','display_returned_elapsed_ms'))
    sampled = integer(p['last_sample_started_elapsed_ms']);observed = integer(history['current_elapsed_ms'])
    need(start <= re <= rr <= de <= dr <= sampled <= observed < limit and (last_returned < 0 or re >= last_returned)
         and observed-sampled < 1500 and observed <= now_ms, 'Contacts final effect order')


def returned_leaf_retirement_read(value, journal, history, now_ms):
    """Existing547 typed read diagnostics; no input or cleanup authority."""
    keys(value, 'schema original_deadline_elapsed_ms started_elapsed_ms '
                'leaf_effect_entered_elapsed_ms leaf_effect_returned_elapsed_ms '
                'leaf_call_return_observed last_sample_started_elapsed_ms '
                'discarded_sample_count last_discarded_reason last_stage '
                'failure_code failure_exception_class maximum_census_age_ms '
                'deadline_extended business_admission_restored serialized_evidence_is_authority')
    need(value['schema'] == 'hepta.profile-returned-leaf-retirement-read.v1'
         and value['leaf_call_return_observed'] is True
         and integer(value['maximum_census_age_ms']) == 1500
         and value['deadline_extended'] is False
         and value['business_admission_restored'] is False
         and value['serialized_evidence_is_authority'] is False
         and value['failure_code'] is None and value['failure_exception_class'] is None
         and value['last_stage'] == 'retirement_census_started',
         'returned leaf read diagnostic failed or granted authority')
    began = integer(value['started_elapsed_ms'])
    deadline = integer(value['original_deadline_elapsed_ms'])
    entered = integer(value['leaf_effect_entered_elapsed_ms'])
    returned = integer(value['leaf_effect_returned_elapsed_ms'])
    sample = integer(value['last_sample_started_elapsed_ms'])
    observed = integer(history['current_elapsed_ms'])
    need(journal['created_elapsed_ms'] <= began <= entered <= returned <= sample
         <= observed <= now_ms and observed < deadline and observed-sample < 1500,
         'returned leaf read original interval or complete census changed')
    count = integer(value['discarded_sample_count'], 0, _MAX_INT)
    reason = value['last_discarded_reason']
    need(reason is None if count == 0 else
         type(reason) is str and reason in ('same_owned_post_remove_cleared_presentation',
                                            'global_leaf_precedes_empty_children'),
         'returned leaf discarded read reason differs')
    return value


def profile_cleanup(value, response, journal, target, now_ms, view=None):
    if value.get('schema') in ('hepta.contacts-readonly-cleanup.v1','hepta.contacts-readonly-cleanup.v2'):
        return contacts_cleanup(value,response,journal,target,now_ms,view)
    need(journal_plan(journal,target)[0] is None, 'declared Contacts session cannot use a single-target cleanup')
    # This consumer accepts the original normal close, never a recovery,
    # undispatched substitute, or retained/detached recent authorization.
    keys(value, 'schema generation display_id target_sha256 user_id user_serial full_uid cleanup_known '
                'live_tasks_absent recents_tasks_absent foreign_tasks_present identity_unknown owned_tasks '
                'public_foreign_recent_history recents_absence_scope' +
                (' normal_cleanup_phase' if 'normal_cleanup_phase' in value else '')+\
                (' returned_leaf_retirement_read' if 'returned_leaf_retirement_read' in value else ''))
    need(value['schema'] == 'hepta.profile-task-cleanup.v1'
         and value['generation'] == journal['generation'] and value['display_id'] == journal['display_id']
         and value['target_sha256'] == journal['target_sha256'], 'original normal profile cleanup domain')
    for name in ('user_id','user_serial','full_uid'):
        need(type(value[name]) is int and value[name] == target[name], 'cleanup full target identity')
    need(all(value[k] is True for k in ('cleanup_known','live_tasks_absent','recents_tasks_absent'))
         and value['foreign_tasks_present'] is False and value['identity_unknown'] is False,
         'original cleanup is unknown or incomplete')
    tasks = value['owned_tasks']
    need(type(tasks) is list and 0 < len(tasks) <= 32, 'normal original owned task proof required')
    owned, leaves, tokens = set(), set(), set()
    for row in tasks:
        keys(row, 'task_id parent_task_id task_token_id user_id user_serial full_uid live_absent recents_absent')
        leaf = integer(row['task_id'],1,_MAX_INT)
        parent = integer(row['parent_task_id'],1,_MAX_INT)
        token = match(row['task_token_id'],UUID)
        need(leaf != parent and leaf not in leaves and token not in tokens, 'cleanup leaf/root/token ambiguity')
        for name in ('user_id','user_serial','full_uid'):
            need(type(row[name]) is int and row[name] == target[name], 'owned cleanup row target differs')
        need(row['live_absent'] is True and row['recents_absent'] is True, 'owned leaf not absent')
        owned.update((leaf,parent));leaves.add(leaf);tokens.add(token)
    if view is not None:
        proof = view['window_after']
        need(sum(all(row[k] == proof[k] for k in ('task_id','parent_task_id','task_token_id'))
                 for row in tasks) == 1, 'captured actual task/token is not the original removed task')
    if 'returned_leaf_retirement_read' in value:
        need('normal_cleanup_phase' not in value, 'two incompatible cleanup read domains')
        returned_leaf_retirement_read(value['returned_leaf_retirement_read'],journal,
                                      value['public_foreign_recent_history'],now_ms)
    history_custody(value['public_foreign_recent_history'],response,target,journal,owned,now_ms)
    if 'normal_cleanup_phase' in value:
        normal_cleanup_phase(value['normal_cleanup_phase'],journal,
                             value['public_foreign_recent_history'],now_ms)
    return sorted(owned)


def broker_terminal(raw, journal, cleanup):
    need(type(raw) is bytes and 0 < len(raw) <= 2097152 and raw.endswith(b'\n')
         and b'\x00' not in raw, 'complete original broker stdout required')
    text = raw.decode('utf-8','strict')
    terminals = []
    for line in text.splitlines():
        if 'hepta.background-broker-terminal.v1' not in line:
            continue
        parsed = strict_json(line.encode(),196608)
        need(parsed.get('schema') == 'hepta.background-broker-terminal.v1', 'broker terminal line malformed')
        need(set(('generation display_id state release_confirmed profile_custody_retained display_scope_sha256 '
                  'public_scope_admission_retired profile_cleanup boot_count_read_retirement_failure reason').split())
             <= set(parsed), 'original broker terminal required fields missing')
        terminals.append((line,parsed))
    need(terminals and len(terminals) <= 8,
         'missing or excessive original broker terminal records')
    value = terminals[-1][1]
    protected = ('schema','generation','display_id','state','release_confirmed','profile_custody_retained',
                 'display_scope_sha256','public_scope_admission_retired','profile_cleanup','boot_count_read_retirement_failure')
    for _,other in terminals:
        need(json.dumps({k:other.get(k) for k in protected},sort_keys=True) ==
             json.dumps({k:value.get(k) for k in protected},sort_keys=True),
             'conflicting original broker terminal custody fields')
    need(value.get('generation') == journal['generation'] and value.get('display_id') == journal['display_id']
         and type(value.get('display_id')) is int and value.get('state') == 'RELEASED'
         and value.get('release_confirmed') is True and value.get('profile_custody_retained') is False
         and value.get('display_scope_sha256') == journal['scope_sha256']
         and value.get('public_scope_admission_retired') is True
         and same_json(value.get('profile_cleanup'), cleanup)
         and value.get('boot_count_read_retirement_failure') is None,
         'original broker terminal does not release this inner scope')
    if cleanup.get('schema') in ('hepta.contacts-readonly-cleanup.v1','hepta.contacts-readonly-cleanup.v2'):
        for _,other in terminals:
            need(same_json(other.get('readonly_launch_plan'),cleanup['readonly_launch_plan']), 'broker declared Contacts plan differs')
    else:
        need(all('readonly_launch_plan' not in other for _,other in terminals), 'unexpected broker Contacts declaration')
    need(type(value.get('reason')) is str and 0 < len(value['reason']) <= 2048, 'broker terminal reason missing')
    return value


TERMINAL_KEYS = ('schema task_id generation target_sha256 scope_sha256 cleanup_known broker_exit_observed '
                 'broker_output_eof broker_output_overflow broker_output_read_failed broker_output_sha256 '
                 'initial_view_captured ax_complete business_goal_verified model_inference_performed '
                 'physical_input_count cleanup error')


def validate_original(files, intent, nonce_digest, now_ms):
    """Validate exact original App/root evidence. Does not by itself grant release."""
    for name in ('RESULT.json','final-journal.json','broker-output.txt'):
        need(name in files and type(files[name]) is bytes, 'missing original file: '+name)
    need(intent.get('dispatch_attempted') is True, 'original UI dispatch was not attempted')
    journal = lease(files['final-journal.json'],intent,now_ms)
    terminal = strict_json(files['RESULT.json'])
    keys(terminal,TERMINAL_KEYS)
    need(terminal['schema'] == 'hepta.explicit-readonly-terminal.v2'
         and all(terminal[k] == journal[k] for k in ('task_id','generation','target_sha256','scope_sha256')),
         'terminal does not belong to original lease')
    need(journal['state'] == 'RELEASED' and journal['spawn_attempted'] is True
         and journal['launch_attempted'] is True and journal['display_id'] > 1,
         'original launched normal-close branch required')
    need(nonce_digest == journal['retained_nonce_sha256'], 'original nonce commitment differs')
    need(all(terminal[k] is True for k in ('cleanup_known','broker_exit_observed','broker_output_eof'))
         and all(terminal[k] is False for k in ('broker_output_overflow','broker_output_read_failed')+_NO)
         and type(terminal['physical_input_count']) is int and terminal['physical_input_count'] == 0
         and terminal['broker_output_sha256'] == sha(files['broker-output.txt']),
         'original broker wait/EOF/read-only/byte commitments are incomplete')
    need(terminal['error'] is None or type(terminal['error']) is str, 'terminal error field type')
    captured = boolean(terminal['initial_view_captured'])
    boolean(terminal['ax_complete'])
    view = None
    if captured:
        need('initial-view.json' in files and 'initial-view.png' in files, 'original capture pair missing')
        view = initial_view(files['initial-view.json'],files['initial-view.png'],journal,intent['selection'])
        need(view['ax_complete'] == terminal['ax_complete'], 'AX terminal flag differs')
    else:
        need(terminal['ax_complete'] is False, 'uncaptured view cannot have complete AX')
    response = journal['last_response']
    need(type(response) is dict and response.get('ok') is True and response.get('state') == 'RELEASED'
         and response.get('operation') == 'close' and response.get('version') == 5
         and response.get('generation') == journal['generation']
         and response.get('display_id') == journal['display_id']
         and response.get('display_name') == 'hepta-bg-'+journal['generation']
         and response.get('flags') == 7040
         and response.get('expires_elapsed_ms') == journal['expires_elapsed_ms']
         and response.get('capture_secure') is False and response.get('always_unlocked') is True
         and response.get('ime_policy') == 'hide'
         and response.get('profile_target_wire') == journal['target_wire']
         and response.get('display_scope_sha256') == journal['scope_sha256']
         and response.get('public_scope_admission_retired') is True
         and response.get('public_scope_closing') is True
         and response.get('profile_custody_retained') is False
         and response.get('profile_cleanup_known') is True
         and same_json(response.get('profile_cleanup'), terminal['cleanup']),
         'original authenticated close readback differs')
    match(response.get('request_id'),UUID)
    for name in ('display_id','flags','expires_elapsed_ms','version'):
        integer(response[name])
    tasks = profile_cleanup(terminal['cleanup'],response,journal,intent['selection'],now_ms,view)
    broker = broker_terminal(files['broker-output.txt'],journal,terminal['cleanup'])
    return {'journal':journal,'terminal':terminal,'view':view,'owned_task_ids':tasks,
            'broker_terminal':broker,'original_cleanup_verified':True,
            'original_broker_wait_for_observed':True,
            'original_broker_pid_published':False,'numeric_exit_code_published':False,
            'initial_view_captured':captured,'ax_complete':terminal['ax_complete'],
            'business_goal_verified':False,'model_inference_performed':False,
            'physical_input_count':0,'grants_action_authority':False}


def allowed_path(relative, task_id=None, digest_only=False):
    if relative in (JOURNAL,PREFERENCE):
        return not digest_only
    if type(task_id) is not str or re.fullmatch(TASK,task_id) is None:
        return False
    prefix = TASK_ROOT+'/'+task_id+'/'
    if not relative.startswith(prefix):
        return False
    name = relative[len(prefix):]
    return name in TASK_FILES and (digest_only if name == 'cleanup.key' else not digest_only)


def private_script(relative, maximum, digest_only=False):
    need(type(relative) is str and '\x00' not in relative and maximum > 0, 'bounded fixed private read')
    parts = relative.split('/')
    need(parts[0] == 'files' and all(re.fullmatch(r'[A-Za-z0-9_.-]+',x) and x not in ('.','..')
                                   for x in parts), 'private descendant path')
    parents = ['/'.join(parts[:i]) for i in range(1,len(parts))]
    guards = []
    for parent in parents:
        quoted = shlex.quote(parent)
        guards.append('[ -d '+quoted+' ] && [ ! -L '+quoted+' ] || exit 41')
        guards.append('[ "$(stat -c %u '+quoted+')" = 10481 ] || exit 41')
    # Only the Context-owned files root may have a platform parent alias. Every
    # descendant and leaf is checked without allowing a symlink or hard link.
    chain = ' '.join(shlex.quote(p) for p in parents)
    q = shlex.quote(relative)
    body = ('sha256sum <&3' if digest_only else 'head -c '+str(maximum+1)+' <&3')
    return ('set -eu; [ "$(id -u)" = 10481 ] || exit 41; '+
            '; '.join(guards)+'; '+
            'parent_before=$(stat -c "%d:%i:%u:%f" '+chain+'); '+
            'if [ ! -e '+q+' ] && [ ! -L '+q+' ]; then exit 40; fi; '+
            '[ -f '+q+' ] && [ ! -L '+q+' ] || exit 41; '+
            'before=$(stat -c "%d:%i:%u:%h:%s:%Y:%Z:%f" '+q+'); '+
            '[ "$(stat -c %u '+q+')" = 10481 ] && [ "$(stat -c %h '+q+')" = 1 ] || exit 41; '+
            '[ "$(stat -c %s '+q+')" -le '+str(maximum)+' ] || exit 42; '+
            'exec 3<'+q+'; opened=$(stat -Lc "%d:%i:%u:%h:%s:%Y:%Z:%f" /proc/self/fd/0 <&3); '+
            '[ "$before" = "$opened" ] || exit 43; '+
            'printf "EROF1\\n%s\\n" "$before"; '+body+'; printf "\\nEROF2\\n"; '+
            'after=$(stat -c "%d:%i:%u:%h:%s:%Y:%Z:%f" '+q+'); '+
            'closed=$(stat -Lc "%d:%i:%u:%h:%s:%Y:%Z:%f" /proc/self/fd/0 <&3); '+
            'parent_after=$(stat -c "%d:%i:%u:%f" '+chain+'); '+
            '[ ! -L '+q+' ] && [ "$before" = "$after" ] && [ "$before" = "$closed" ] '+
            '&& [ "$parent_before" = "$parent_after" ] || exit 43; '+
            'printf "%s\\n" "$after"')


def parse_private(raw, maximum, digest_only=False):
    need(type(raw) is bytes and raw.startswith(b'EROF1\n'), 'private file framing missing')
    meta_raw, remain = raw[6:].split(b'\n',1)
    meta = meta_raw.decode('ascii').split(':')
    need(len(meta) == 8 and all(re.fullmatch(r'[0-9]+',x) for x in meta[:-1])
         and re.fullmatch(r'[0-9a-fA-F]+',meta[-1]), 'private lstat fields invalid')
    device,inode,uid,links,size,mtime,ctime = map(int,meta[:-1])
    mode = int(meta[-1],16)
    need(uid == OWNER_UID and links == 1 and stat.S_ISREG(mode) and size <= maximum
         and stat.S_IMODE(mode) & 0o077 == 0, 'private file owner/mode/link/bound differs')
    if digest_only:
        digest_line, tail = remain.split(b'\n',1)
        need(size == 64 and re.fullmatch(rb'[0-9a-f]{64}  -',digest_line), 'nonce digest read differs')
        body = digest_line[:64].decode('ascii')
    else:
        body, tail = remain[:size],remain[size:]
        need(len(body) == size, 'private full bytes missing')
    need(tail == b'\nEROF2\n'+meta_raw+b'\n', 'private file changed or output incomplete')
    return body, {'device':device,'inode':inode,'uid':uid,'links':links,'bytes':size,
                  'mtime_seconds':mtime,'ctime_seconds':ctime,'mode':mode,
                  'before_after_fd_and_path_equal':True}


def read_private(phone, relative, directory, name, api, *, optional=False, task_id=None, digest_only=False):
    need(allowed_path(relative,task_id,digest_only), 'private read is outside this exact v2 task')
    maximum = 196608 if relative == JOURNAL else 32768 if relative == PREFERENCE else TASK_FILES[relative.rsplit('/',1)[1]]
    script = private_script(relative,maximum,digest_only)
    phone.scripts.add(script)
    rc, raw = phone.command(['run-as',PKG,'sh','-c',script], 'explicit-read-'+name,
                            allowed=(0,40) if optional else (0,))
    meta = {'relative_path':relative,'exit_code':rc,'digest_only':digest_only,
            'nonce_bytes_exported':False,'automatic_retry':False}
    value = None
    if rc == 0:
        value, info = parse_private(raw,maximum,digest_only)
        meta['stat'] = info
        if digest_only:
            meta['sha256'] = value
        else:
            path = directory/name
            api.put(path,value)
            meta['file'] = api.reference(path)
    else:
        need(raw == b'', 'missing private read returned unexpected bytes')
        meta['missing'] = True
    api.put(directory/(name+'.read.json'),api.encoded(meta))
    return value,meta


def list_tasks(phone, directory, name, api):
    script = ('set -eu; [ "$(id -u)" = 10481 ] || exit 41; '
        '[ -d files ] && [ ! -L files ] && [ "$(stat -c %u files)" = 10481 ] || exit 41; '
        'if [ ! -e '+TASK_ROOT+' ] && [ ! -L '+TASK_ROOT+' ]; then printf "ERN1\\nNONE\\nERN2\\nNONE\\n"; exit 0; fi; '
        '[ -d '+TASK_ROOT+' ] && [ ! -L '+TASK_ROOT+' ] && [ "$(stat -c %u '+TASK_ROOT+')" = 10481 ] || exit 41; '
        'before=$(stat -c "%d:%i:%u:%f" '+TASK_ROOT+'); printf "ERN1\\n%s\\n" "$before"; n=0; '
        'for entry in '+TASK_ROOT+'/*; do '
        '[ -e "$entry" ] || [ -L "$entry" ] || continue; n=$((n+1)); [ "$n" -le 256 ] || exit 42; '
        '[ -d "$entry" ] && [ ! -L "$entry" ] && [ "$(stat -c %u "$entry")" = 10481 ] || exit 41; '
        'printf "%s\\n" "$entry"; done; '
        'after=$(stat -c "%d:%i:%u:%f" '+TASK_ROOT+'); [ "$before" = "$after" ] || exit 43; '
        'printf "ERN2\\n%s\\n" "$after"')
    phone.scripts.add(script)
    _,raw = phone.command(['run-as',PKG,'sh','-c',script], 'explicit-task-names')
    need(len(raw) <= 16384 and raw.endswith(b'\n'), 'bounded complete v2 task-name census')
    lines = raw.decode('ascii').splitlines()
    need(len(lines) >= 4 and lines[0] == 'ERN1' and lines[-2] == 'ERN2'
         and lines[1] == lines[-1], 'task-name census changed')
    names = lines[2:-2]
    prefix = TASK_ROOT+'/'
    need(all(x.startswith(prefix) for x in names), 'task-name census changed parent')
    names = [x[len(prefix):] for x in names]
    need(len(names) <= 256 and len(set(names)) == len(names)
         and all(re.fullmatch(TASK,x) for x in names), 'task-name census contains unknown descendants')
    if lines[1] == 'NONE':
        need(not names, 'absent task parent returned entries')
    else:
        parts = lines[1].split(':')
        need(len(parts) == 4 and all(re.fullmatch(r'[0-9]+',x) for x in parts[:3])
             and re.fullmatch(r'[0-9a-fA-F]+',parts[3]) and int(parts[2]) == OWNER_UID
             and stat.S_ISDIR(int(parts[3],16)), 'v2 task-root identity unavailable')
    path = directory/(name+'.txt');api.put(path,raw)
    return sorted(names),api.reference(path)


def device_clock(phone, directory, name, api):
    _,raw = phone.command(['cat','/proc/uptime'], 'explicit-elapsed')
    need(re.fullmatch(rb'[0-9]+(?:\.[0-9]+)? [0-9]+(?:\.[0-9]+)?\n',raw), 'complete boot elapsed clock required')
    from decimal import Decimal
    elapsed = int(Decimal(raw.split()[0].decode())*1000)
    _,boot = phone.command(['cmd','settings','get','global','boot_count'], 'explicit-boot-count')
    need(re.fullmatch(rb'[0-9]+\n',boot), 'actual BOOT_COUNT required')
    count = int(boot.strip());integer(count,0,_MAX_INT)
    api.put(directory/(name+'-uptime.txt'),raw)
    api.put(directory/(name+'-boot-count.txt'),boot)
    return {'elapsed_ms':elapsed,'boot_count':count,
            'uptime':api.reference(directory/(name+'-uptime.txt')),
            'boot':api.reference(directory/(name+'-boot-count.txt'))}


def window_state_absence(raw, display, owned):
    need(type(raw) is bytes and 0 < len(raw) <= 8388608 and raw.endswith(b'\n')
         and b'\x00' not in raw, 'complete WindowManager window census required')
    text = raw.decode('utf-8','strict')
    need(text.startswith('WINDOW MANAGER WINDOWS (dumpsys window windows)\n')
         and '  mGlobalConfiguration=' in text
         and not re.search(r'(?im)^(?:Permission Denial:|(?:java|android)\.[A-Za-z0-9_.$]*(?:Exception|Error):|Exception(?:\s|:)|Error:|Dump timed out\b|Unknown command:|DUMP OF SERVICE[^\r\n]*(?:timeout|truncated))',text),
         'WindowManager window census unavailable')
    pattern = r'(?m)^  Window #([0-9]+) Window\{[^\r\n]+\}:\s*$'
    starts = list(re.finditer(pattern,text))
    need(starts and [int(v.group(1)) for v in starts] == list(range(len(starts))),
         'WindowManager window census missing rows')
    rows = []
    for index,mark in enumerate(starts):
        end = starts[index+1].start() if index+1 < len(starts) else text.index('  mGlobalConfiguration=',mark.end())
        block = text[mark.end():end]
        matches = re.findall(r'(?m)^\s+mDisplayId=([0-9]+)(?: taskId=([0-9]+))?\s+mSession=',block)
        need(len(matches) == 1, 'original window display/task identity unavailable')
        where,task = int(matches[0][0]),int(matches[0][1]) if matches[0][1] else None
        need(where != display and (task is None or task not in owned), 'original inner window remains')
        rows.append({'display_id':where,'task_id':task})
    need(not re.search(r'\bmDisplayId='+str(display)+r'\b',text)
         and not re.search(r'(?m)^\s*Display #'+str(display)+r':',text),
         'inner window or accessibility display record remains')
    return {'complete':True,'rows':len(rows),'original_display_windows_absent':True,
            'original_task_windows_absent':True,'raw_sha256':sha(raw)}


def process_census_script(journal):
    """Inspect global process arguments on-device; never export those arguments."""
    generation = match(journal.get('generation'), UUID)
    encoded_generation = base64.b64encode(generation.encode('ascii')).decode('ascii')
    # Encoded generation avoids counting the read-only sh command itself.
    # ps completes before the loop; its matching values remain shell builtins.
    # No global command line, nonce, scope or matching PID is returned.
    return ('set -efu; raw=$(ps -A -o PID,ARGS 2>/dev/null) || exit 61; '
            '[ "${#raw}" -le 8388608 ] || exit 62; '
            'generation=$(printf %s '+shlex.quote(encoded_generation)+' | base64 -d) || exit 63; '
            'printf "%s\\n" "$raw" | { '
            'IFS= read -r header || exit 64; set -- $header; '
            '[ "$#" = 2 ] && [ "$1" = PID ] && [ "$2" = ARGS ] || exit 65; '
            'count=0; matched=0; seen=" "; '
            'while IFS= read -r line; do '
            'set -- $line; [ "$#" -ge 2 ] || exit 66; pid=$1; '
            'case "$pid" in ""|0|0*|*[!0-9]*) exit 67;; esac; '
            '[ "${#pid}" -le 10 ] || exit 67; '
            'case "$seen" in *" $pid "*) exit 68;; esac; seen="$seen$pid "; '
            'count=$((count+1)); [ "$count" -le 65536 ] || exit 69; '
            'case "$line" in *"$generation"*) matched=$((matched+1));; esac; '
            'done; [ "$count" -ge 1 ] || exit 70; '
            'printf "EROP1\\ngeneration_sha256='+sha(generation.encode('ascii'))+
            '\\nprocess_count=%s\\nmatching_generation_count=%s\\ncomplete=true\\nEROP2\\n" "$count" "$matched"; }')


def process_match_absence(raw, journal):
    need(type(raw) is bytes and 0 < len(raw) <= 512 and b'\x00' not in raw,
         'bounded privacy-preserving process evidence required')
    expected = sha(match(journal.get('generation'), UUID).encode('ascii')).encode('ascii')
    pattern = (rb'EROP1\ngeneration_sha256=([0-9a-f]{64})\n'
               rb'process_count=([1-9][0-9]{0,4})\nmatching_generation_count=([0-9]{1,5})\n'
               rb'complete=true\nEROP2\n')
    found = re.fullmatch(pattern, raw)
    need(found is not None and found.group(1) == expected,
         'original generation process check framing or binding differs')
    count, matched = int(found.group(2)), int(found.group(3))
    need(count <= 65536 and matched <= count, 'process census count invalid')
    need(matched == 0, 'original broker generation remains in current command census')
    return {'complete':True,'process_count':count,'matching_generation_command_absent':True,
            'global_process_arguments_exported':False,'matching_pids_exported':False,
            'original_pid_not_published':True,'historical_pid_death_claimed':False,'raw_sha256':sha(raw)}


def validate_current(snapshot, windows_raw, detail_raw, processes_raw, original, api):
    journal = original['journal'];display = journal['display_id']
    owned = set(original['owned_task_ids'])
    need(type(snapshot) is dict and display not in snapshot['power']['displays'],
         'original inner DisplayManager display remains')
    windows = api.p.parse_windows(windows_raw)
    need(display not in windows, 'original inner WindowManager display remains')
    for name in ('live_tasks','internal','visible','hidden'):
        rows = snapshot['tasks'][name]
        need(type(rows) is dict, 'complete original live/recent task section missing')
        for row in rows.values():
            need(type(row) is dict and type(row.get('task_id')) is int, 'task census row incomplete')
            need(row['task_id'] not in owned and row.get('display_id') != display and row.get('last_display_id') != display,
                 'original task/root or inner-display recent/live task remains')
    window_proof = window_state_absence(detail_raw,display,owned)
    process_proof = process_match_absence(processes_raw,journal)
    return {'display_manager_absent':True,'window_manager_display_absent':True,
            'owned_leaf_root_live_and_recents_absent':True,
            'window_states':window_proof,'processes':process_proof,
            'personal_same_package_tasks_not_global_blockers':True}


def require_selected_target(selected, state):
    need(type(state.get('target_package')) is str and selected.get('package') == state['target_package']
         and type(state.get('target_user')) is int and type(selected.get('user_id')) is int
         and selected['user_id'] == state['target_user'] == USER_ID,
         'saved explicit selection differs from this original create target package/user')
    return selected


def context_identity(state):
    need(type(state.get('task')) is dict and state.get('ui_launch_attempted') is True
         and type(state.get('display_id')) is int and state['display_id'] > 1
         and not state.get('start_attempted') and not state.get('released'),
         'a fresh ordinary owned controller with no business Start is required')
    match(state.get('apk_sha256'),HASH)
    match(state.get('generation'),UUID)
    match(state.get('target_package'),r'[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+')
    integer(state.get('target_user'),USER_ID,USER_ID)
    return {'controller_target_package':state['target_package'],'controller_target_user':state['target_user'],
            'session_id':state['session_id'],'controller_generation':state['generation'],
            'outer_display_id':state['display_id'],'outer_task':json.loads(json.dumps(state['task'])),
            'controller_apk_sha256':state['apk_sha256'],'controller_version_code':state['version_code'],
            'controller_version_name':state['version_name'],'phone_boot':state['phone_boot'],
            'host_boot':state['host_boot']}


def require_intent(state):
    intent = state.get('explicit_readonly_attempt')
    need(type(intent) is dict and intent.get('schema') == SCHEMA+'.once', 'original readonly intent missing')
    identity = context_identity(state)
    need(all(intent.get(k) == v for k,v in identity.items()), 'outer/original installation identity changed')
    match(intent.get('inspection_sha256'),HASH)
    expected_once = sha((SCHEMA+'\n'+str(identity['session_id'])+'\n'+identity['controller_generation']
                         +'\n'+intent['inspection_sha256']+'\n'+BUTTON).encode())
    need(intent.get('once_id') == expected_once and intent.get('button') == BUTTON,
         'original once/inspection binding differs')
    boolean(intent['dispatch_attempted'])
    need(intent['dispatch_outcome'] in ('NOT_DISPATCHED','UNKNOWN_UNTIL_COMMAND_COMPLETES','INPUT_COMMAND_RETURNED_ZERO'),
         'original dispatch outcome differs')
    need(intent['dispatch_attempted'] or intent['dispatch_outcome'] == 'NOT_DISPATCHED', 'dispatch order differs')
    return intent


def prepare(phone, state, out, label, api):
    need(not state.get('explicit_readonly_attempt'), 'this outer scope already consumed its readonly request')
    identity = context_identity(state)
    need(state['host_started_monotonic'] + 900 - time.monotonic() >= 125,
         'original outer lifetime must still contain the 90-second readonly lease and its readback')
    directory = out/('explicit-'+label);directory.mkdir(mode=0o700)
    active,active_meta = read_private(phone,JOURNAL,directory,'active.json',api,optional=True)
    need(active is None, 'an original v2 lease already exists; it cannot be adopted')
    raw,pref_meta = read_private(phone,PREFERENCE,directory,'selection.json',api)
    selected = require_selected_target(preference(raw), state)
    names,names_ref = list_tasks(phone,directory,'baseline-task-names',api)
    clock = device_clock(phone,directory,'prepared',api)
    result = dict(identity,selection=selected,baseline_tasks=names,boot_count=clock['boot_count'],
                  prepared_elapsed_ms=clock['elapsed_ms'],clock=clock,
                  selection_ref=pref_meta['file'],baseline_ref=names_ref,
                  active_absence=active_meta,prepared_host_monotonic=time.monotonic())
    api.put(directory/'PREPARED.json',api.encoded(result))
    result['prepared_ref'] = api.reference(directory/'PREPARED.json')
    return result


def recheck(phone, state, out, prepared, api):
    final = prepare(phone,state,out,'rechecked',api)
    need({k:v for k,v in final.items() if k in context_identity(state)} ==
         {k:v for k,v in prepared.items() if k in context_identity(state)}, 'outer scope changed before readonly button')
    need(final['selection'] == prepared['selection']
         and final['selection_ref']['sha256'] == prepared['selection_ref']['sha256']
         and final['baseline_tasks'] == prepared['baseline_tasks']
         and final['boot_count'] == prepared['boot_count'], 'saved selection or original task baseline changed')
    final['first_prepared_ref'] = prepared['prepared_ref']
    return final


def arm(state, prepared, inspection_ref):
    need(not state.get('explicit_readonly_attempt'), 'readonly request is single-use')
    identity = context_identity(state)
    need(all(prepared.get(k) == v for k,v in identity.items()), 'prepared outer scope changed')
    need(time.monotonic()-prepared['prepared_host_monotonic'] <= 30, 'readonly preparation is stale')
    match(inspection_ref.get('sha256'),HASH)
    need(inspection_ref['sha256'] in state['used_inspections']
         and state.get('last_input',{}).get('inspection') == inspection_ref
         and state['last_input'].get('target',{}).get('text') == BUTTON,
         'readonly arm requires this consumed normal UI inspection')
    intent = dict(prepared)
    intent.update(schema=SCHEMA+'.once',button=BUTTON,inspection_sha256=inspection_ref['sha256'],
                  inspection_ref=inspection_ref,dispatch_attempted=False,dispatch_outcome='NOT_DISPATCHED',
                  automatic_retry=False,lease_milliseconds=90000,model_inference_performed=False,
                  business_goal_verified=False,original_nonce_bytes_exported=False)
    intent['once_id'] = sha((SCHEMA+'\n'+str(identity['session_id'])+'\n'+identity['controller_generation']
                            +'\n'+inspection_ref['sha256']+'\n'+BUTTON).encode())
    state['explicit_readonly_attempt'] = intent


def mark_dispatch(state):
    intent = require_intent(state)
    need(intent['dispatch_attempted'] is False, 'original readonly input cannot be dispatched twice')
    intent['dispatch_attempted'] = True
    intent['dispatch_outcome'] = 'UNKNOWN_UNTIL_COMMAND_COMPLETES'


def mark_ack(state):
    intent = require_intent(state)
    need(intent['dispatch_attempted'] is True and intent['dispatch_outcome'] == 'UNKNOWN_UNTIL_COMMAND_COMPLETES',
         'readonly acknowledgement is not for its original dispatch')
    need(state['last_input']['dispatch_outcome'] == 'INPUT_COMMAND_RETURNED_ZERO',
         'actual original Phone acknowledgement missing')
    intent['dispatch_outcome'] = 'INPUT_COMMAND_RETURNED_ZERO'


def bind_original(intent, journal, reference):
    names = ('task_id','generation','scope_sha256','retained_nonce_sha256',
             'created_elapsed_ms','expires_elapsed_ms','display_id')
    if intent.get('bound'):
        prior = intent['bound']
        need(all(prior[k] == journal[k] for k in names if k != 'display_id'), 'original binding changed')
        need(prior['display_id'] == -1 or prior['display_id'] == journal['display_id'], 'original display changed')
        if prior['display_id'] == -1 and journal['display_id'] > 1:
            prior['display_id'] = journal['display_id']
    else:
        intent['bound'] = {k:journal[k] for k in names}
        intent['original_journal_ref'] = reference
    declared, _ = journal_plan(journal,intent['selection'])
    if declared is not None:
        previous = intent['bound'].get('readonly_launch_plan_sha256')
        need(previous is None or previous == declared['plan_sha256'], 'original Contacts declaration changed')
        intent['bound']['readonly_launch_plan_sha256'] = declared['plan_sha256']


def current_absence(phone, state, directory, original, api):
    """Two current read-only censuses corroborate, never replace, the original close."""
    intent = require_intent(state)
    deadline = time.monotonic()+30
    saved_command = phone.command
    reads = [0]
    def bounded_read(argv,label,**kwargs):
        need(argv and argv[0] in ('dumpsys','cat','cmd','run-as','sh'), 'absence check is read-only')
        remaining = deadline-time.monotonic()
        need(remaining > 0 and reads[0] < 36, 'bounded current absence read expired')
        reads[0] += 1
        kwargs['timeout'] = min(kwargs.get('timeout',20),remaining)
        return saved_command(argv,label,**kwargs)
    phone.command = bounded_read
    samples = []
    try:
        for index in (1,2):
            label = 'inner-current-'+str(index)
            begin = device_clock(phone,directory,label+'-before',api)
            need(begin['boot_count'] == intent['boot_count'], 'inner absence boot changed')
            snapshot = api.physical(phone,directory,label)
            script = process_census_script(original['journal'])
            phone.scripts.add(script)
            _,processes = phone.command(['sh','-c',script], label+'-processes')
            api.put(directory/(label+'-processes.txt'),processes)
            end = device_clock(phone,directory,label+'-after',api)
            need(end['boot_count'] == begin['boot_count'] and end['elapsed_ms'] >= begin['elapsed_ms'],
                 'inner absence clock changed')
            windows_path = directory/(label+'-windows.txt')
            details_path = directory/(label+'-window-details.txt')
            checked = validate_current(snapshot,api.regular(windows_path),
                                       api.regular(details_path),processes,original,api)
            checked.update(started_elapsed_ms=begin['elapsed_ms'],finished_elapsed_ms=end['elapsed_ms'],
                           raw_files={name:api.reference(directory/(label+'-'+name+'.txt'))
                             for name in ('windows','window-details','activities','displays','recents','processes')})
            samples.append(checked)
        need(samples[0]['finished_elapsed_ms'] <= samples[1]['started_elapsed_ms'],
             'two independent absence reads are not ordered')
        active,meta = read_private(phone,JOURNAL,directory,'active-after-current.json',api,optional=True)
        need(active is None, 'original durable barrier reappeared during current absence')
        return {'schema':SCHEMA+'.current-absence','samples':samples,'current_absence_verified':True,
                'active_journal_absence':meta,'read_commands':reads[0],
                'historical_cleanup_rewritten':False,'original_lease_extended':False,
                'automatic_resume':False,'grants_action_authority':False}
    finally:
        phone.command = saved_command


def collect(phone, state, out, label, api):
    if not state.get('explicit_readonly_attempt'):
        return None
    directory = out/(label+'-explicit-readonly');directory.mkdir(mode=0o700)
    status = {'schema':SCHEMA+'.observation','phase':'AWAITING_ORIGINAL_TASK',
              'task_id':None,'start_observed':False,'cleanup_known':False,
              'original_cleanup_verified':False,'current_absence_verified':False,
              'no_inner_request_dispatched':False,'initial_view_captured':False,'ax_complete':False,
              'readonly_check_passed':False,'business_goal_verified':False,
              'model_inference_performed':None,'physical_input_count':None,
              'host_target_app_inputs':0,'outer_release_is_inner_proof':False,
              'automatic_retry':False,'grants_action_authority':False,'files':{}}
    try:
        intent = require_intent(state)
        status['once_id'] = intent['once_id']
        status['input_dispatch_outcome'] = intent['dispatch_outcome']
        names,names_ref = list_tasks(phone,directory,'current-task-names',api)
        status['task_names'] = names_ref
        need(set(intent['baseline_tasks']).issubset(names), 'original task-name baseline was removed')
        new = sorted(set(names)-set(intent['baseline_tasks']))
        active,meta = read_private(phone,JOURNAL,directory,'active-before.json',api,optional=True)
        status['files']['active_before'] = meta
        clock = device_clock(phone,directory,'binding',api)
        need(clock['boot_count'] == intent['boot_count'], 'original boot changed')
        if not intent['dispatch_attempted']:
            need(not new and active is None, 'new readonly resource exists without this original dispatch')
            status.update(phase='NO_INNER_REQUEST_DISPATCHED',no_inner_request_dispatched=True)
        elif not new:
            need(active is None and not intent.get('bound'), 'original active/bound task directory missing')
            status['phase'] = 'AWAITING_ORIGINAL_TASK_NO_RETRY'
        else:
            need(len(new) == 1, 'multiple new original task directories; cannot guess ownership')
            task = new[0]
            if intent.get('bound'):
                need(task == intent['bound']['task_id'], 'new task does not match original binding')
            if active is not None:
                actual = lease(active,intent,clock['elapsed_ms'])
                need(actual['task_id'] == task, 'active lease differs from new original task')
                bind_original(intent,actual,meta['file'])
            prefix = TASK_ROOT+'/'+task+'/'
            files = {}
            for name in ('final-journal.json','RESULT.json','broker-output.txt','initial-view.json','initial-view.png'):
                raw,read_meta = read_private(phone,prefix+name,directory,name,api,optional=True,task_id=task)
                status['files'][name] = read_meta
                if raw is not None:
                    files[name] = raw
            after = device_clock(phone,directory,'original-files-after',api)
            need(after['boot_count'] == intent['boot_count'], 'original file read crossed reboot')
            if 'final-journal.json' in files:
                actual = lease(files['final-journal.json'],intent,after['elapsed_ms'])
                need(actual['task_id'] == task, 'final lease differs from new original task')
                bind_original(intent,actual,status['files']['final-journal.json']['file'])
            if intent.get('bound'):
                status.update(task_id=task,start_observed=True,identity=dict(intent['bound']),
                              target={k:intent['selection'][k] for k in
                                      ('user_id','user_serial','full_uid','package','component','version_code','target_sha256')})
            status['phase'] = 'AWAITING_ORIGINAL_TERMINAL'
            if all(name in files for name in ('final-journal.json','RESULT.json','broker-output.txt')):
                digest,nonce_meta = read_private(phone,prefix+'cleanup.key',directory,'cleanup-key-digest',api,
                                                task_id=task,digest_only=True)
                status['files']['nonce_digest'] = nonce_meta
                original = validate_original(files,intent,digest,after['elapsed_ms'])
                api.put(directory/'ORIGINAL-VALIDATION.json',api.encoded(original))
                status['original_validation'] = api.reference(directory/'ORIGINAL-VALIDATION.json')
                status['original_cleanup_verified'] = True
                # Publication is ordered terminal -> final journal -> unlink. A
                # remaining active journal is never ignored just because files exist.
                current_active,active_meta = read_private(phone,JOURNAL,directory,'active-before-current.json',api,optional=True)
                status['files']['active_before_current'] = active_meta
                need(current_active is None, 'original durable v2 journal has not been retired')
                absence = current_absence(phone,state,directory,original,api)
                api.put(directory/'CURRENT-ABSENCE.json',api.encoded(absence))
                status['current_absence'] = api.reference(directory/'CURRENT-ABSENCE.json')
                status.update(phase='ORIGINAL_INNER_CLEANUP_AND_CURRENT_ABSENCE_VERIFIED',
                              current_absence_verified=True,cleanup_known=True,
                              initial_view_captured=original['initial_view_captured'],
                              ax_complete=original['ax_complete'],
                              readonly_check_passed=original['initial_view_captured'] and original['ax_complete'],
                              model_inference_performed=False,physical_input_count=0,
                              original_broker_wait_for_observed=True,
                              original_broker_pid_published=False,numeric_exit_code_published=False,
                              original_error=original['terminal']['error'])
    except Exception as error:
        status['phase'] = 'EVIDENCE_INCOMPLETE_OR_REFUSED'
        status['error'] = type(error).__name__+': '+str(error)
        status['cleanup_known'] = False
        status['readonly_check_passed'] = False
    api.put(directory/'OBSERVATION.json',api.encoded(status))
    status['observation_ref'] = api.reference(directory/'OBSERVATION.json')
    state['explicit_readonly_last_observation'] = status
    return status


def reconcile(observation, state):
    intent = require_intent(state)
    value = observation.get('explicit_readonly')
    need(type(value) is dict and value.get('schema') == SCHEMA+'.observation'
         and value.get('once_id') == intent['once_id'], 'current original readonly observation missing')
    need(value.get('business_goal_verified') is False and value.get('grants_action_authority') is False
         and value.get('outer_release_is_inner_proof') is False, 'readonly result authority differs')
    return value


def require_release(observation, state):
    if not state.get('explicit_readonly_attempt'):
        return
    value = reconcile(observation,state)
    if value.get('no_inner_request_dispatched') is True:
        need(require_intent(state)['dispatch_attempted'] is False and value.get('start_observed') is False,
             'no-dispatch branch conflicts with original start')
        return
    need(value.get('start_observed') is True and value.get('cleanup_known') is True
         and value.get('original_cleanup_verified') is True
         and value.get('current_absence_verified') is True,
         'outer release requires this original inner terminal and independent current absence')
