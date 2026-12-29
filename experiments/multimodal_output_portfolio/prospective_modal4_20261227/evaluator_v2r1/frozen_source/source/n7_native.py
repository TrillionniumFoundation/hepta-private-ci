"""Fresh4L scalar session with complete auxiliary typed callbacks.

This new N7 profile does not call the N2 full-endpoint39 retainer. Its23
native callbacks are separately identified original core snapshots under
the unchanged generic bounded graph format. They are not counted as zero
native work merely because the storage kind is the legacy auxiliary name.
"""
from collections import Counter
import qvi_batch as q
import ndu_weighted_driver as driver
from native_c0_client import NativeClient
from modal_native_adapter import ModalNativeAdapter


class FreshFour:
    def __init__(self,binding,recorder,before_compute):
        self.recorder=recorder;self.before_compute=before_compute
        self.originals=[];self.receipts=[];self.client=None;self.adapter=None
        try:
            self.client=NativeClient(binding,retain=self.retain,before_compute=before_compute)
            self.adapter=ModalNativeAdapter(q,driver,self.client)
        except BaseException:
            if self.client is not None and not self.client.closed:self.client.abort()
            raise

    def retain(self,value):
        receipt=self.recorder.snapshot('pe7.native_original',value)
        self.originals.append(value);self.receipts.append(receipt)
        if len(self.originals)>64:
            raise ValueError('Bounded failed native prefix; original return retained first')
        return receipt

    def close(self):
        self.client.close()
        rows=self.originals
        operations=Counter((r.get('operation'),r.get('phase')) for r in rows)
        commands=[r['command'] for r in rows if r.get('operation')=='native_numeric' and r.get('phase')=='request']
        terminal=[r for r in rows if r.get('operation')=='native_worker_terminal']
        if (self.client.failed or not self.client.closed or self.client.sequence!=6
                or len(self.client.contexts)!=4 or len(rows)!=23
                or commands!=['HELLO']+['LINEARIZE']*4+['QUIT']
                or operations[('native_c0_scalar','request')]!=4
                or operations[('native_c0_scalar','returned')]!=4
                or len(terminal)!=1 or terminal[0]['exit_code']!=0 or terminal[0]['failed']):
            raise ValueError('Exact fresh4 LINEARIZE, zeroVJP,23 original callbacks and clean terminal')
        return {'native_original_callbacks':23,'commands':tuple(commands),
            'contexts':4,'new_LINEARIZE':4,'VJP_FD_compile':0,
            'callback_receipts':tuple(self.receipts),'terminal':terminal[0],
            'storage_role':'core_snapshot','storage_label':'pe7.native_original',
            'N2_full_endpoint39_contract_not_used':True}

    def abort(self):
        if self.client is not None and not self.client.closed:self.client.abort()


def verify_saved_native(originals):
    """Read-only sequence/transport check, not native computation."""
    from hashlib import sha256
    if type(originals) is not tuple or len(originals)!=23:
        raise ValueError('All23 exact saved N7 native originals')
    requests={};returns={};scalars=[];terminal=[];starts=[]
    for value in originals:
        op=value.get('operation');phase=value.get('phase')
        if op=='native_worker_start':starts.append(value)
        elif op=='native_numeric':
            target=requests if phase=='request' else returns if phase=='returned' else None
            if target is None or value['sequence'] in target:raise ValueError('Unique raw numeric request/return')
            raw=bytes.fromhex(value['raw_hex'])
            if not raw.endswith(b'\n') or b'\r' in raw:raise ValueError('Original LF transport')
            field='request_sha256' if phase=='request' else 'return_sha256'
            hashed=raw[:-1] if phase=='request' else raw
            if sha256(hashed).hexdigest()!=value[field]:raise ValueError('Complete raw transport SHA')
            target[value['sequence']]=value
        elif op=='native_c0_scalar':scalars.append(value)
        elif op=='native_worker_terminal':terminal.append(value)
        else:raise ValueError('Unexpected native callback in a claimed clean session')
    if (set(requests)!=set(range(1,7)) or set(returns)!=set(requests)
            or [requests[i]['command'] for i in range(1,7)]!=['HELLO']+['LINEARIZE']*4+['QUIT']
            or len(starts)!=2 or [x['phase'] for x in starts]!=['request','returned']
            or starts[0]['binding']!=starts[1]['binding'] or len(scalars)!=8
            or len(terminal)!=1 or terminal[0]['exit_code']!=0 or terminal[0]['failed']):
        raise ValueError('Exact successful actual native session matrix')
    for i in range(1,7):
        if requests[i]['command']!=returns[i]['command']:raise ValueError('Same native command')
    for i in range(0,8,2):
        before,after=scalars[i:i+2]
        if (before['phase']!='request' or after['phase']!='returned'
                or before['conditioning_digest']!=after['step']['conditioning_digest']
                or after['old_closed_step_reused'] is not False
                or after['covariance_forced_to_one'] is not False):
            raise ValueError('Actual scalar conditioning and fresh result')
    return {'saved_callbacks':23,'LINEARIZE':4,'new_native_calls_by_readback':0,
        'raw_transport_SHA_checked':True,'factor_reuse':False}
