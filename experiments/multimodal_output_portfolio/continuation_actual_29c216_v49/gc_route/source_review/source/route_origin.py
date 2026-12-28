"""Select a fixed input-only subgraph of the admitted original 58b6 point."""
from fractions import Fraction
import hashlib
import math
import re
import struct
import numpy as np
from rm_io import need, pin, same
from saved_point import open_point
from route_evidence import RouteEvidence
import route_contract as C


def sha(x):
    need(type(x) is str and re.fullmatch('[0-9a-f]{64}',x) is not None, 'Complete original identity')
    return x

def array(x, shape):
    need(type(x) is np.ndarray and x.dtype.str == '<f8' and x.shape == shape
         and not x.flags.writeable and np.isfinite(x).all(), 'Complete immutable original F64 words')
    return x

def phase_one(evidence, label, phase, count=2):
    all_entries = evidence.labels.get(label, ())
    need(len(all_entries) == count, 'Fixed original label multiplicity: '+label)
    chosen = [e for e in all_entries if e['phase'] == phase]
    need(len(chosen) == 1, 'Unique original row/phase: '+label)
    return evidence.value(chosen[0]), chosen[0]

def seal(domain, arrays):
    h = hashlib.sha256(domain.encode('ascii')+b'\0')
    for name,a in arrays:
        h.update(name.encode('ascii')+b'\0'+repr(a.shape).encode('ascii')+b'\0')
        h.update(a.tobytes(order='C'))
    return h.hexdigest()

def load(files, point_spec, state):
    archive, result, binding, admission, old = open_point(files, point_spec)
    state['archive'] = archive; state['evidence'] = old
    evidence = RouteEvidence(archive, result['run_identity'])
    old.close(); state['evidence'] = evidence
    need(result['source_manifest_sha256'] == C.POINT_SHA and point_spec['job_id'] == C.POINT_JOB,
         'This single completed original point')
    index, index_entry = phase_one(evidence, 'gc.complete_row_index', C.PHASE)
    need(index['packet_identity'] == C.PACKET and index['new_target_reads'] == 0
         and index['hard_codec_calls'] == 0 and index['old_paid_overwrite_called'] is False
         and type(index['node_returns']) is tuple and len(index['node_returns']) == 9,
         'Original complete row0 generation index')
    for k in ('identity','base_identity','owner_identity','critic_identity','kernel_source_id',
              'root_identity','parent_identity','policy_identity','fee_identity'):
        sha(index[k])
    bare = {k:v for k,v in index.items() if k != 'identity'}
    need(index['identity'] == seal('actual-active-N2-row:'+repr(bare), ()), 'Original row index word identity')
    policy, pe = phase_one(evidence, 'gc.visible_policy:return', C.PHASE)
    need(policy['allowed'] == (True,)*5 and policy['inverse_temperature'] == 4.0
         and policy['routing_floor'] == 0 and policy['identity'] == index['policy_identity'],
         'Saved complete original five-action routing support')
    array(policy['policy'],(5,)); array(policy['log_policy'],(5,))
    need(np.all(policy['policy']>0), 'Positive original action words')
    domain = 'natural400.visible-modal-critic.source.v1:policy:'+repr((
        policy['critic_identity'],policy['allowed'],policy['inverse_temperature'].hex()))
    need(policy['identity'] == seal(domain,(('policy',policy['policy']),('log_policy',policy['log_policy']))),
         'Saved policy/log/support complete identity without recomputing softmax')
    fee_record, fe = phase_one(evidence,'gc.fixed_fee_contract',C.PHASE)
    need(fee_record['original']['fee_identity'] == index['fee_identity'], 'Same actual fixed price record')
    ledger, le = phase_one(evidence,'gc.actual_physics_and_prefix_ledger',C.PHASE)
    need(ledger['failed'] is False and ledger['reserved'] == ledger['limits'] == ledger['returned_work'],
         'Original complete offline prefix/physics ledger retained in full')
    nodes = {}
    for key, identity, ack in index['node_returns']:
        need(key == C.KEYS[len(nodes)] and key not in nodes, 'Exactly ordered Stop plus eight children')
        label = 'gc.stop_current_output' if key == ('stop',) else 'gc.actual_child_output'
        n = evidence.ack(ack,label,C.PHASE)
        need(n['key'] == key and n['identity'] == identity and n['packet_identity'] == C.PACKET
             and n['base_identity'] == index['base_identity'] and n['owner_identity'] == index['owner_identity'],
             'Full actual node reference and common owner/input')
        need(type(n['raws']) is tuple and type(n['outputs']) is tuple
             and len(n['raws']) == len(n['outputs']) == 4, 'Four full raw and output buffers')
        for a,s in zip(n['raws'],C.SHAPES): array(a,s)
        for a,s in zip(n['outputs'],C.SHAPES): array(a,s)
        v = n['state']; cls = v.get('__retained_class__')
        fields = set(C.STATE_SHAPES) | {'__retained_class__'}
        if cls == 'natural400_readout.StateWords': fields.add('identity'); sha(v['identity'])
        need(cls in ('natural400_readout.StateWords','qvi_batch.State') and set(v) == fields,
             'Only complete inert physical400 state, never a live constructor')
        for k,s in C.STATE_SHAPES.items(): array(v[k],s)
        need(n['time']['physical_ticks'] == (0 if key == ('stop',) else 16)
             and n['time']['C0_reference_h'] == 1.0
             and n['time']['these_three_clocks_are_distinct'] is True, 'All original clocks remain separate')
        if key != ('stop',):
            need(n['parent_identity'] == index['parent_identity'], 'Original physical/raw common parent')
            for k in ('physical_identity','flow_identity','event_identity'): sha(n[k])
        nodes[key] = n
    events = []
    for m in range(4):
        label = 'gc.event_log_words.0.'+str(m)+'.request'
        e = evidence.labels.get(label,())
        need(len(e) == 1 and e[0]['phase'] == 'fresh_f_objective', 'Original row0 event input before log')
        value = evidence.value(e[0])
        need(set(value) == {'args','kwargs'} and value['kwargs'] == {}
             and type(value['args']) is tuple and len(value['args']) == 1, 'Original event log call ABI')
        a = array(value['args'][0],(2,))
        q,p = (float(x) for x in a)
        need(1/16 <= p <= 15/16 and struct.pack('<d',q) == struct.pack('<d',1.0-p),
             'Same original RN64 complement wire domain')
        need(nodes[('paid',m,-1)]['event_identity'] == nodes[('paid',m,1)]['event_identity'],
             'Both saved signed children reference one event identity')
        events.append({'q_f64_le':a[:1].tobytes().hex(),'p_f64_le':a[1:].tobytes().hex(),
                       'original_request_entry':e[0]})
    entries = evidence.labels.get('encoder_gc.observed_file:return',())
    need(len(entries) == 8 and all(e['phase']=='new_observed_inputs' for e in entries),
         'Original input-only two-by-four file order')
    raw_inputs = tuple(evidence.value(e) for e in entries[:4])
    need(all(type(x) is bytes and 0 < len(x) <= 65536 for x in raw_inputs), 'Full original public input payloads')
    for raw,desc in zip(raw_inputs,binding['observed'][0]):
        same(pin(raw),{k:desc[k] for k in ('bytes','sha256')}, 'Saved input words versus original actual binding')
    need(len(evidence.checked) == C.COUNTS['selected_original_graphs'], 'Exactly 21 selected source graphs')
    need(files.written <= C.SOURCE_EVIDENCE_CAP, 'Complete selected originals fit source evidence cap')
    return {'index':index,'nodes':nodes,'policy':policy,'events':tuple(events),
        'fees':fee_record,'ledger':ledger,'raw_inputs':raw_inputs,
        'origin':{'index_entry':index_entry,'policy_entry':pe,'fee_entry':fe,'ledger_entry':le,
            'point_source_manifest_sha256':C.POINT_SHA,'point_job_id':C.POINT_JOB,
            'run_identity':result['run_identity'],'original_complete_actual_counts':result['actual_counts'],
            'source_admission':admission,'old_five_values_used_for_sampling':False,
            'original_keep_live_is_historical_not_a_new_capability':index['keep_live'],
            'independently_recomputed_node_identity_without_cache':False}}
