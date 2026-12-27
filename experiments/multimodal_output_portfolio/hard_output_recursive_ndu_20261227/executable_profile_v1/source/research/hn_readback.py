"""Read every newly saved typed graph after complete close; no science replay."""
import hashlib
from actor72_support import digest
from a72g_typed import decode_capture
from n4_return_reader import read_captures, read_events
from hn_contract import EXPECTED_CAPTURES, EXPECTED_EVENTS, EXPECTED_FRAMES, PAIRED_COUNTS, UNPAIRED_COUNTS


def verify(root, state, close):
    recorder=state['recorder']
    if (close['status']!='ACKNOWLEDGED_COMPLETE' or close['error'] is not None
            or close['storage_failed'] is not False
            or any(close[k]!=EXPECTED_CAPTURES for k in ('captures_recorded','captures_durable'))
            or any(close[k]!=EXPECTED_EVENTS for k in ('events_recorded','events_durable'))
            or any(close['frontier'][k]!=EXPECTED_FRAMES for k in ('completed_frames','durable_frames'))
            or close['pending_capture_names'] or close['pending_content_records']
            or close['pending_array_cache_entries'] or close['failed_frames_recorded']
            or close['failed_frames_durable']):
        raise ValueError('Complete matching new group close; no pending tail becomes success')
    if len(recorder.names)!=EXPECTED_CAPTURES:
        raise ValueError('Fixed complete capture-name sequence')
    expected_rows={row['name']:row for row in recorder.rows}
    identities={};counts={};commands={};wire_returns={};scalar_handles=[];vjp_handles=[]
    final=None;terminal=None;complete_primal={};baseline=None
    for name,cap in read_captures(root,tuple(recorder.names)):
        original=decode_capture(cap)
        row=expected_rows[name]
        if digest(original)!=row['value_digest']:
            raise ValueError('Whole returned/request graph changed: '+name)
        scope,value=original['scope'],original['record']
        if (scope!=row['scope'] or value['operation']!=row['operation']
                or value['phase']!=row['phase'] or value.get('id')!=row['id']):
            raise ValueError('Saved full callback identity')
        m=cap['manifest'];identities[name]={
            'manifest_sha256':m['frame']['manifest_sha256'],'frame_sha256':m['frame']['sha256'],
            'frame_sequence':m['frame_sequence'],'capture_sequence':m['capture_sequence'],
            'scope':scope,'operation':value['operation'],'phase':value['phase'],
            'complete_value_digest':row['value_digest']}
        key=value['operation']+':'+value['phase'];counts[key]=counts.get(key,0)+1
        if value['operation']=='native_numeric':
            seq=value['sequence'];raw=bytes.fromhex(value['raw_hex'])
            if not raw.endswith(b'\n') or b'\r' in raw:
                raise ValueError('Full original native line')
            if value['phase']=='request':
                if seq in commands or hashlib.sha256(raw[:-1]).hexdigest()!=value['request_sha256']:
                    raise ValueError('Unique complete native request hash')
                commands[seq]=value
            elif value['phase']=='returned':
                if seq in wire_returns or hashlib.sha256(raw).hexdigest()!=value['return_sha256']:
                    raise ValueError('Unique complete native returned line')
                parts=raw[:-1].decode('ascii').split('\t')
                if (seq not in commands or parts[:4]!=['OK',str(seq),value['command'],commands[seq]['request_sha256']]
                        or parts[-1]!='DENY_ALL'):
                    raise ValueError('Original native request/return authority-free pair')
                wire_returns[seq]=value
        if value['operation']=='native_c0_scalar' and value['phase']=='returned':
            primal=dict(value['step']['native_primal'])
            handle=primal['handle'];scalar_handles.append(handle)
            if (commands[handle]['command']!='LINEARIZE' or value['old_closed_step_reused'] is not False
                    or value['covariance_forced_to_one'] is not False):
                raise ValueError('New session original native C/B handle')
        if value['operation']=='native_c0_reverse' and value['phase']=='request':
            vjp_handles.append(dict(value['step']['native_primal'])['handle'])
        if value['operation']=='evaluate_hard_ndu' and value['phase']=='returned':
            complete_primal[scope]=value['value']
            if scope=='baseline': baseline=value['value']
        if value['operation']=='hard_ndu_fixed_study': final=value['value']
        if value['operation']=='native_worker_terminal': terminal=value
    expected={op+':'+phase:n for op,n in PAIRED_COUNTS.items() for phase in ('request','returned')}
    expected.update({op+':returned':n for op,n in UNPAIRED_COUNTS.items()})
    if counts!=expected or len(identities)!=EXPECTED_CAPTURES:
        raise ValueError('Every fixed numerical/source callback fully read')
    if set(commands)!=set(range(1,123)) or set(wire_returns)!=set(commands):
        raise ValueError('All 122 native wire request/return pairs')
    pattern=['HELLO']+['LINEARIZE']*20+['VJP']*20+['LINEARIZE']*80+['QUIT']
    if [commands[i]['command'] for i in range(1,123)]!=pattern:
        raise ValueError('One original primal+reverse followed by four fresh FD primals')
    # Reverse visits root-to-leaf while forward is leaf-to-root. Membership
    # and unique occurrence, not forward issue order, define the correct gate.
    if (len(set(scalar_handles))!=100 or len(scalar_handles)!=100
            or len(vjp_handles)!=20 or set(vjp_handles)!=set(scalar_handles[:20])):
        raise ValueError('Exactly baseline handles reversed once; FD handles not reused')
    if (terminal is None or terminal['exit_code']!=0 or terminal['failed'] is not False
            or terminal['terminated_on_failure'] is not False or terminal['stdout_tail_hex']!=''
            or terminal['stderr_hex']!='' or terminal['commands']!=122 or terminal['contexts']!=100):
        raise ValueError('Complete fresh native terminal and both full streams')
    if set(complete_primal)!={'baseline','D0_plus','D0_minus','D1_plus','D1_minus'}:
        raise ValueError('All fixed endpoints completely retained')
    if (baseline['backward_performed'] is not True
            or any(v['backward_performed'] is not False or v['parameter_bars'] is not None
                   for k,v in complete_primal.items() if k!='baseline')):
        raise ValueError('Only one actual reverse; absent FD reverse is not zero bars')
    if final is None or digest(final)!=digest(state['result']):
        raise ValueError('Complete final scientific output differs')
    events=list(read_events(root))
    if (len(events)!=2 or events[0]['tag']!='hard_ndu_actual_counts'
            or events[1]['tag']!='hard_ndu_complete_return_index'
            or events[0]['data']!=recorder.record() or events[1]['data']!=recorder.rows):
        raise ValueError('Actual counts/index and complete durable original events')
    return {'schema':'ndu.actor72.hard-ndu.complete-readback.v1','passed':True,
            'captures_read':len(identities),'events_read':len(events),'frames':EXPECTED_FRAMES,
            'callback_counts':counts,'captures':identities,'native_commands':122,
            'new_linearize':100,'new_VJP':20,'fresh_native_terminal':terminal,
            'baseline_parameter_bar_words':72,'four_complete_FD_endpoints':True,
            'final_study_identity':final['identity'],'new_scientific_calls_in_readback':0}
