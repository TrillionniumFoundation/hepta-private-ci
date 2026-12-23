"""Explicit eval-only bank decoding with the frozen independent byte/codec kernel."""
import math
import struct

import audit_bank as old
from audit_codec import decode, MODES
from audit_bundle import need, sha

MODE = 'fixed-checkpoint-eval'


class EvaluationBank:
    def __init__(self, root):
        # Reuse full295 hash admission only. Never call the old train-first load.
        self._bank = old.BankAudit(root,mode='pilot')
        self.loaded = False
        self.packets = None

    @property
    def admission(self):
        return dict(self._bank.admission,semantic_mode=MODE,
                    old_train_or_pilot_scope_relabelled=False)

    def load(self):
        need(not self.loaded,'One explicit eval-only semantic load')
        source = self._bank
        chosen = [(i,p) for i,p in enumerate(source.manifest['packets']) if p['split']=='eval']
        need([i for i,_ in chosen]==list(range(8)),'Frozen eval0..7 selected before payload reads')
        packets=[]
        for index,packet in chosen:
            need(all(type(packet[k]) is list and len(packet[k])==4
                     for k in ('targets','inputs','encoder_rows')),'Four typed modalities')
            targets_raw=[source._take(r,32768,'eval','target') for r in packet['targets']]
            inputs_raw=[source._take(r,32768,'eval','input') for r in packet['inputs']]
            targets=[decode(m,v) for m,v in enumerate(targets_raw)]
            inputs=[decode(m,v) for m,v in enumerate(inputs_raw)]
            need(all(v[0] is True for v in targets+inputs),'Valid fixed targets/damaged inputs')
            text=''.join(c if c.isspace() or j%2==0 else '_'
                         for j,c in enumerate(targets_raw[0].decode('utf-8')))
            need(inputs_raw[0]==text.encode('utf-8'),'Original character-index corruption')
            for mode in (1,2,3):
                wanted=list(targets[mode][1])
                if mode==1:
                    for y in range(8,24):
                        for x in range(8,24):
                            wanted[96*y+3*x:96*y+3*x+3]=[128]*3
                elif mode==2:
                    wanted[4000:12000]=[0]*8000
                else:
                    wanted[3072:9216]=[128]*6144
                need(tuple(wanted)==inputs[mode][1],'Original deterministic numeric corruption')
            words=source._take(packet['embedding'],12288,'eval','embedding')
            need(len(words)==12288,'Four768-dimensional original F32 blocks')
            values=struct.unpack('<3072f',words)
            need(all(math.isfinite(v) for v in values),'Finite original embedding words')
            for mode,row in enumerate(packet['encoder_rows']):
                chunk=words[3072*mode:3072*(mode+1)]
                need(row['modality']==MODES[mode]
                     and row['input_sha256']==sha(inputs_raw[mode])
                     and row['unit_f32_sha256']==sha(chunk)
                     and abs(math.fsum(v*v for v in values[768*mode:768*(mode+1)])-1)<=1e-4,
                     'Original mode/input/unit vector identity and unchanged norm tolerance')
            packets.append(dict(index=index,split='eval',mask_f32=struct.pack('<4f',1,1,1,1),
                targets=targets,target_sha256=[sha(v) for v in targets_raw],
                embedding_sha256=sha(words),embedding_bytes=len(words)))
        self.loaded=True
        self.packets=packets
        return packets

    def verify_accesses(self, record):
        need(self.loaded,'Complete explicit eval-only access schedule')
        source=self._bank
        expected,identities=[],{}
        for packet in source.manifest['packets'][:8]:
            need(packet['split']=='eval','Selected split must remain eval')
            for key,kind in (('targets','target'),('inputs','input'),('embedding','embedding')):
                rows=[packet[key]] if key=='embedding' else packet[key]
                for row in rows:
                    old.file_descriptor(row)
                    need(source.expected[row['name']]==row,'Full295 binding for each access')
                    expected.append(dict(split='eval',kind=kind,name=row['name']))
                    need(identities.setdefault(row['name'],dict(row))==row,'Stable original identity')
        need(len(expected)==72 and source.accesses==expected and source.identities==identities,
             'Exact independent8*(4target+4input+1embedding) order')
        need(type(record) is dict and set(record)=={'records','identities'}
             and record==dict(records=expected,identities=identities),'Original eval access log')
        return dict(mode=MODE,evaluation_accesses=72,training_accesses=0,
            full295_hashed_before_semantic_reads=True,exact_access_order=True,
            producer_access_execution_independently_observed=False)

    def postcheck(self):
        result=self._bank.postcheck()
        need(all(r['split']=='eval' for r in self._bank.accesses),'No training semantic read')
        return dict(result,semantic_mode=MODE,old_scope_relabelled=False)
