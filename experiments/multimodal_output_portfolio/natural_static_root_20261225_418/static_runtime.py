"""Target-free actual static delivery. Only selected heads are evaluated."""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import time
import torch
import neural_media_codecs as codec
from memory_codec import admit, compose
from memory_inputs import Observation
from stateful_phase_media import StatefulPhaseMedia
from static_policy import bits, fee, SETUP, INITIAL, STOP, COPY, MODEL_SHA
from static_ledger import Ledger, CarryObserver


def tensor_bytes(value):
    return value.detach().contiguous().numpy().tobytes(order='C')


class ExecutionFailure(RuntimeError):
    def __init__(self,error,ledger):
        super().__init__(str(error))
        self.original_type=type(error).__name__
        self.ledger=ledger.record()


@dataclass(frozen=True)
class Output:
    mode: int
    generated: bool
    raw: bytes
    decoded: tuple
    payload_identity: dict
    head_identity: object


@dataclass(frozen=True)
class Delivery:
    plan: str
    context: int
    outputs: tuple
    charge: F
    receipt: dict


def execute(model,body,observation,plan,store,prefix):
    """No target, reward, old payload, selection, hidden innovation or actor argument."""
    g=bits(plan)
    if type(model) is not StatefulPhaseMedia or type(observation) is not Observation:
        raise TypeError('Exact original model and admitted observation')
    if (observation.embedding.shape!=(4,768) or observation.mask.shape!=(4,)
            or len(observation.memories)!=4):
        raise ValueError('Single original four-modality observation')
    ledger=Ledger()
    started=time.perf_counter()
    try:
        ledger.charge('memory_admission_and_validation',SETUP)
        memories=tuple(ledger.call(f'memory_admit_{m}',admit,m,observation.memories[m].raw)
                       for m in range(4))
        identity={'embedding_sha256':hashlib.sha256(tensor_bytes(observation.embedding)).hexdigest(),
                  'mask_sha256':hashlib.sha256(tensor_bytes(observation.mask)).hexdigest(),
                  'memory_sha256':[memory.sha256 for memory in memories]}
        outputs=[]
        state=None
        with torch.no_grad(), CarryObserver(model.engine,ledger,store,prefix) as observer:
            if any(g):
                ledger.charge('initial_bundle_reservation',INITIAL)
                state=ledger.call('begin',model.begin,observation.embedding,observation.mask,body)
            for mode,generate in enumerate(g):
                store.check_time('static delivery '+prefix+' mode '+str(mode))
                memory=memories[mode]
                units=memory.visible_count if generate else len(memory.raw)
                ledger.charge(f'mode_{mode}_copy_attempt',COPY*units)
                head_identity=None
                if generate:
                    head=ledger.call(f'head_{mode}',model.head,state,mode,0)
                    head_identity=store.write(f'{prefix}/head_{mode}.f32le',tensor_bytes(head))
                    raw,decoded=ledger.call(f'compose_{mode}',compose,memory,head)
                else:
                    # A new stored delivery is made from observed input, never an old generated payload.
                    raw=memory.raw
                    decoded=ledger.call(f'copy_decode_{mode}',codec.decode,mode,raw)
                payload=ledger.call(f'payload_write_{mode}',store.write,f'{prefix}/payload_{mode}.bin',raw)
                outputs.append(Output(mode,generate,raw,decoded,payload,head_identity))
            ledger.charge('terminal_stop_and_delivery',STOP)
            if state is not None:
                state=ledger.call('stop_state',model.stop,state)
        expected=fee(plan,[m.visible_count for m in memories],[len(m.raw) for m in memories])
        if ledger.paid!=expected:
            raise AssertionError('Actual charge sequence differs from frozen tariff')
        if (ledger.completed.get('begin',0)!=int(any(g))
                or ledger.completed.get('initial_carry',0)!=int(any(g))
                or any(ledger.completed.get(f'head_{m}',0)!=int(g[m]) for m in range(4))
                or any(ledger.completed.get(f'compose_{m}',0)!=int(g[m]) for m in range(4))):
            raise AssertionError('Actual selected-head work contract differs')
        if any(g):
            if (len(observer.traces)!=1 or observer.traces[0]['steps']!=4
                    or observer.traces[0]['shape']!=[1,2,4,2]
                    or state.remaining!=2 or not state.stopped or state.observations
                    or state.physical_macro_steps!=4
                    or hashlib.sha256(tensor_bytes(state.physical)).hexdigest()!=observer.traces[0]['final']['sha256']):
                raise AssertionError('Original full-state initial carry or STOP differs')
        elif observer.traces:
            raise AssertionError('Direct-copy plan performed a physical call')
        receipt={'completed':True,'plan':plan,'context':observation.index,'input_identity':identity,
            'model_sha256':MODEL_SHA,'outputs':[{'mode':o.mode,'generated':o.generated,
                'payload':o.payload_identity,'head':o.head_identity,'valid':bool(o.decoded[0]),
                'decoded_length':len(o.decoded[1])} for o in outputs],
            'valid_four':all(o.decoded[0] for o in outputs),
            'nonempty_text':bool(outputs[0].decoded[0] and outputs[0].decoded[1]),
            'ledger':ledger.record(),'physical_traces':observer.traces,
            'actor_calls':0,'continuation_calls':0,'innovation':0,
            'actual_generation_seconds':time.perf_counter()-started,
            'declared_tariff_is_not_hardware_cost':True}
        store.json(prefix+'/DELIVERY.json',receipt)
        return Delivery(plan,observation.index,tuple(outputs),expected,receipt)
    except Exception as error:
        failure={'completed':False,'plan':plan,'context':observation.index,
                 'error_type':type(error).__name__,'error_message':str(error),
                 'ledger':ledger.record(),'actual_generation_seconds':time.perf_counter()-started}
        try:
            store.json(prefix+'/DELIVERY_FAILURE.json',failure)
        except Exception as receipt_error:
            ledger.events.append({'event':'failure_receipt_write_failed',
                'type':type(receipt_error).__name__,'message':str(receipt_error)})
        raise ExecutionFailure(error,ledger) from error
