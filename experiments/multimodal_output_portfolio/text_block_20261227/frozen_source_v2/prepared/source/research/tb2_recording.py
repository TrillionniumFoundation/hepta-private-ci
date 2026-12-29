"""Exact inherited recording, with scoped internal-codec hooks and live seals."""
from dataclasses import fields,is_dataclass
import numpy as np
from fractions import Fraction
import memory_codec as memory
import neural_media_codecs as codec
from actor72_io import save
from actor72_support import digest
from n4_return_pack import FILE,RecordReader,scan_log,admit_group_checkpoint
from n4_return_reader import _expand_capture
from a72g_typed import decode_capture,INERT

def inert(value):
    if value is None or type(value) in (str,bytes,bool,int,float,Fraction,np.ndarray):return value
    if type(value) is tuple:return tuple(inert(x) for x in value)
    if type(value) is list:return [inert(x) for x in value]
    if type(value) is dict:return {inert(k):inert(v) for k,v in value.items()}
    if is_dataclass(value):
        return {INERT:type(value).__module__+'.'+type(value).__qualname__,
            **{f.name:inert(getattr(value,f.name)) for f in fields(value)}}
    raise TypeError('No opaque loader/Path/function in retained scientific graph: '+type(value).__name__)

HOOKS=((memory,'admit','codec_memory_admit'),(memory,'serialize_integers','codec_serialize'),
       (codec,'decode','codec_decode'),(memory,'assert_visible','codec_assert_visible'),
       (memory,'reward_corruption_check','codec_corruption_check'),
       (codec,'quality','codec_quality'),(codec,'joint_quality','codec_joint_quality'))

class CodecHooks:
    def __init__(self,meter):self.meter=meter;self.saved=[]
    def __enter__(self):
        for owner,name,label in HOOKS:
            original=getattr(owner,name)
            def wrapped(*args,_fn=original,_label=label,**kwargs):
                return self.meter.call(_label,_fn,*args,**kwargs)
            self.saved.append((owner,name,original));setattr(owner,name,wrapped)
        return self
    def __exit__(self,*exc):
        for owner,name,original in reversed(self.saved):setattr(owner,name,original)
        self.saved.clear();return False

def retain_live_phase(meter,label,named_values):
    """Two unique durable phase seals; never overwrite old once-only checkpoint.

    Uses the exact old framing/typed expansion after actual writer fsync and
    full readback. No Store append occurs between the captured frontier and
    typed verification. Not a process-success or later-tail attestation.
    """
    if label not in ('INITIAL_GENERATION','FINAL_GENERATION'):raise ValueError('Two fixed boundaries')
    names=[];expected=[]
    for key,value in named_values:
        names.append(meter.snapshot(label+'_'+key,value));expected.append(value)
    meter.store.flush(label+'_before_target_boundary')
    observed=meter.store.writer.verify_all()
    marker=meter.store._checkpoint_document('hepta.pure-group-readback-checkpoint.v4')
    groups=admit_group_checkpoint(marker)
    marker_path=meter.store.root/(label+'_ACK.json')
    marker_pin=save(marker_path,marker)
    index=scan_log(meter.store.root/FILE,acknowledged_groups=groups)
    if observed!={k:marker['file'][k] for k in ('bytes','sha256')}:
        raise ValueError('Actual writer full prefix identity')
    if (index['bytes']!=observed['bytes'] or index['sha256']!=observed['sha256']
        or index['frame_count']!=marker['frontier']['durable_frames']
        or index['last_frame_sha256']!=marker['frontier']['last_durable_frame_sha256']
        or len(index['captures'])!=marker['captures_durable']
        or len(index['events'])!=marker['events_durable']):
        raise ValueError('Whole original prefix and actual durable frontier')
    index['durability_checkpoint']={'name':marker_path.name,**marker_pin,'schema':marker['schema']}
    pins=[];reader=RecordReader(index['path'])
    try:
        for name,value in zip(names,expected):
            cap=_expand_capture(index['captures'][name],index,reader)
            decoded=decode_capture(cap,actual_actor24_classes=False)
            if digest(decoded)!=digest(inert(value)):raise ValueError('Full typed actual phase return differs')
            m=cap['manifest'];pins.append({'capture':name,'manifest_sha256':m['frame']['manifest_sha256'],
                'frame_sha256':m['frame']['sha256'],'capture_sequence':m['capture_sequence']})
    finally:reader.close()
    certificate={'phase':label,'writer_prefix':observed,'ack_file':marker_pin,
       'captures':tuple(pins),'complete_typed_return_readback':True,
       'all_expected_values':len(expected),'source_and_process_authentication_still_required':True}
    meter.snapshot(label+'_certificate',certificate);meter.store.flush(label+'_certificate_durable')
    return certificate
