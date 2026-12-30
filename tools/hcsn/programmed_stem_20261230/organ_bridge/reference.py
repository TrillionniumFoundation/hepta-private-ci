"""Independent expected transcript from the fixed lab inputs and Java observations."""
from hashlib import sha256
from pathlib import Path
import json
from struct import pack
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from android_calendar import export as calendar
from hia_feedback.native import Native, Q, S

IDS = ('hepta.lab:router', 'hepta.lab:alarm', 'hepta.lab:calendar', 'hepta.lab:audit')
ROLES = (7, 8, 8, 5)
NAMES = ('alarm_set', 'alarm_query', 'alarm_remove', 'calendar_set', 'calendar_query', 'calendar_remove')


def require(condition):
    if not condition:
        raise ValueError('organ bridge check failed')


def digest(*parts):
    return sha256(b''.join(parts)).digest()


def lut():
    with tempfile.TemporaryDirectory(dir=HERE) as directory:
        saved = tempfile.tempdir
        try:
            tempfile.tempdir = directory
            native = Native()
        finally:
            tempfile.tempdir = saved
    table = bytearray()
    for mask in range(32):
        for kind in range(2):
            for action in range(3):
                w = Q if mask & (1 << action) else 0
                v = Q if mask & (1 << (kind+3)) else 0
                y = native.gate(native.mass(w, v, 1, 0), S//2)
                require(y == (S//2 if w and v else 0))
                table.append(int(y > 0))
    require(sum(sum(table[i:i+6]) == 1 for i in range(0, 192, 6)) == 6)
    return bytes(table), native.calls


def canonical(type_name, version, fields):
    # Exact HPTC subset used by CellCapabilityProfileV1, CellDefinitionV2 and CellStepReceiptV1.
    def text(v):
        b = v.encode('ascii')
        return pack('>H', len(b)) + b
    result = b'HPTC\x00\x01' + text('hepta.platform.types.canonical-digest.v1')
    result += text('hepta.types:' + type_name) + pack('>II', version, len(fields))
    for key, value in sorted(fields.items()):
        result += text(key)
        if type(value) is int:
            result += b'\x02' + pack('>Q', value)
        elif type(value) is str:
            result += b'\x08' + text(value)
        else:
            require(type(value) is bytes and len(value) == 32)
            result += b'\x07' + value
    return digest(result)


def definitions(scope, table):
    result = []
    for cell, role in zip(IDS, ROLES):
        common = {'role':role, 'owner-module':'hepta.lab.organ', 'state-schema':digest(b'HCS1'),
                  'objective':digest(cell.encode()), 'fallback-role':2**64-1}
        capability = canonical('cell-capability-profile-v1', 1, {
            **common, 'observation-schema':digest(b'HCA1'), 'output-schema':digest(b'HC-step'),
            'input-port':digest(b'q24-in'), 'output-port':digest(b'q24-out'),
            'termination-port':digest(b'undo'), 'persistence':0, 'update-mode':0,
            'resource-budget':digest(b'rows=11,depth=11,cells=4'), 'evaluation-profile':scope})
        definition = canonical('cell-definition-v2', 2, {
            **common, 'cell':cell, 'generation':1, 'scope':scope, 'lineage':digest(b'organ-bridge-v1'),
            'capability':capability, 'parameter-bundle':digest(table), 'port-abi':digest(b'HCA1'),
            'evidence-owner':'hepta.lab.replay'})
        result.append((capability, definition))
    return result


def qdigest(domain, values):
    return digest(domain, pack('>Q',len(values)), pack('>'+len(values)*'q', *values))


def reference():
    table, calls = lut()
    rows = calendar.requests(HERE.parent / 'calendar_eval' / 'LAB_INPUT.json')
    packet = calendar.wire(rows)
    java = json.loads((HERE.parent / 'android_calendar' / 'CHECK.json').read_bytes())
    require(java['runtime'] == 'local_jvm')
    receipt = java['receipt']
    calendar.verify(rows, json.dumps(receipt).encode())
    scope = digest(packet)
    defs = definitions(scope, table)
    previous = scope
    before = bytes.fromhex(calendar.snapshot(0, {}))
    active = []
    undo = []
    trace, lines = [], []
    for n in range(len(rows)+receipt['undo_count']):
        reverse = int(n >= len(rows))
        if not reverse:
            observed = receipt['observations'][n]
            index = n+1
            outcome = observed['outcome']
            visible = observed['visible_ids']
            after = bytes.fromhex(observed['state_sha256'])
            link = bytes(32)
        else:
            index, visible, link = undo.pop()
            outcome = 'restored'
            after = bytes.fromhex(receipt['restored_sha256'][n-len(rows)])
        row = rows[index-1]
        # Use the textual request label, independently of the HIA table lookup.
        route = NAMES.index(row['object']+'_'+row['action'])
        selected = 1 + route//3
        status = 3 if outcome == 'conflict' else 0
        statuses = [0, status if selected==1 else 1, status if selected==2 else 1, status]
        original = calendar.row_bytes(index, row)
        x = [b<<16 for b in bytes([reverse])+original]
        y = [Q*int(route==j) for j in range(6)] + x
        inp = qdigest(b'hepta.neuron.shared-encoder.input.q24.v1', x)
        feature = qdigest(b'hepta.neuron.shared-encoder.feature.q24.v1', y)
        tick = qdigest(b'hepta.neuron.input-features.q24.v1', y)
        frontier = digest(b'organ:frontier', previous, inp, feature, tick, link)
        resource = digest(b'organ:features', pack('>HH',len(x),len(y)))
        ids = ','.join(visible) or '-'
        witnesses = []
        for lane, (capability, definition) in enumerate(defs):
            output = digest(b'organ:output', bytes([lane, route, statuses[lane]]),
                            outcome.encode(), b'\0', ids.encode())
            witnesses.append(canonical('cell-step-receipt-v1',1, {
                'cell':IDS[lane], 'generation':1, 'scope':scope, 'role':ROLES[lane],
                'capability':capability, 'input-frontier':frontier, 'state-predecessor':before,
                'state-successor':after, 'output':output, 'uncertainty-ppm':1_000_000,
                'ood-ppm':1_000_000, 'resource-receipt':resource, 'evidence':digest(definition,tick),
                'status':statuses[lane]}))
        root = digest(b'organ:step',previous,*witnesses)
        if outcome in ('removed','added'):
            undo.append((index, active, root))
            active = visible
        lines.append(' '.join([str(n+1), str(index), str(reverse), str(route), outcome, ids] +
                     [v.hex() for v in [before,after,inp,feature,tick,link,*witnesses,root]]))
        trace.append(dict(step=n+1, request=index, reverse=bool(reverse), event=NAMES[route],
                          outcome=outcome, visible_ids=visible, before=before.hex(), after=after.hex(),
                          witnesses=[v.hex() for v in witnesses], chain=root.hex()))
        previous, before = root, after
    require(not undo and before.hex() == calendar.snapshot(0, {}))
    text = ('\n'.join(lines)+'\n').encode()
    return packet, table, text, dict(
        schema='hepta.organ-bridge.reference.v1', authority='DENY_ALL', external_actions=0,
        measured_rust=False, expected_trace=trace, expected_trace_sha256=digest(text).hex(),
        expected_final_chain=previous.hex(), wire_sha256=scope.hex(),
        definitions=[dict(cell=name,capability=c.hex(),definition=d.hex()) for name,(c,d) in zip(IDS,defs)],
        hia_calls=calls, hia_table_sha256=digest(table).hex(), python_java_checked=True)


if __name__ == '__main__':
    print(json.dumps(reference()[3],sort_keys=True,indent=2))
