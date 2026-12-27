"""New two-phase target gate; no widening of Bank.reward_targets or old Tree ABI."""
import json,hashlib
from pathlib import Path
import neural_media_codecs as codec
from actor72_io import relative
from actor72_support import digest
from tb2_inputs import _file
from tb2_contract import ORDINALS,EPISODES,GROUPS,SELECTED_SHA

class TargetGate:
    def __init__(self,admitted,public):
        self.admitted=admitted;self.public=public
        self.initial=None;self.final=None;self.rows=[];self.values={};self.opens=[]
        self.descriptor_reads=0;self.target_payload_reads=0;self.failed=False

    def _seal(self,certificate,phase):
        if (type(certificate) is not dict or certificate.get('phase')!=phase
            or certificate.get('complete_typed_return_readback') is not True
            or certificate.get('all_expected_values')!=12):
            raise ValueError('All twelve bundles and complete durable typed readback first')
        return digest(certificate)

    def _payload(self,i,m,meter):
        if (i,m) in self.values:raise RuntimeError('One target read/decode per row and modality')
        desc=self.rows[i]['targets'][m];root=self.admitted['binding']['target_rows'][i]['files_root']
        pin={'path':str(Path(root)/relative(desc['name'])),'bytes':desc['bytes'],'sha256':desc['sha256']}
        # Before-attempt state and actual returned source bytes are both retained.
        self.opens.append({'row':i,'mode':m,'phase':'attempt','pin':pin})
        raw=meter.call('target_payload_read',_file,pin,32768)
        self.target_payload_reads+=1
        self.opens.append({'row':i,'mode':m,'phase':'returned','pin':pin})
        out=meter.call('target_decode_entry',codec.decode,m,raw)
        if not out[0]:raise ValueError('Actual original target must decode completely')
        self.values[i,m]=out
        return out

    def training_text(self,certificate,meter):
        try:
            if self.initial is not None or self.failed:raise RuntimeError('No target gate retry')
            self.initial=self._seal(certificate,'INITIAL_GENERATION')
            meter.snapshot('target_gate_before_training_text',self.record())
            for i in ORDINALS:
                desc=self.admitted['binding']['target_rows'][i]['descriptor']
                raw=meter.call('target_descriptor_read',_file,desc,65536)
                self.descriptor_reads+=1
                value=json.loads(raw)
                if (type(value) is not dict or set(value)!={'row','source','targets','trace','partial_source'}):
                    raise ValueError('Original Range target-return ABI, not old full-GET row schema')
                row=value['row'];expected=self.admitted['target_metadata'][i]
                metadata=expected['metadata'];source=value['source']
                if (row.get('id')!=EPISODES[i] or row.get('candidate_index')!=i
                    or row.get('participant_id')!=metadata['participant_id']
                    or row.get('source_group')!=GROUPS[i]
                    or row.get('experimental_split')!='prospective'
                    or row.get('annotation_source_split')!=metadata['public_split']
                    or row.get('source_url')!=metadata['source_url']
                    or row.get('target_or_annotation_visible_to_generator') is not False
                    or source.get('episode_id')!=EPISODES[i]
                    or source.get('url')!=metadata['source_url']
                    or source.get('selection_sha256')!=SELECTED_SHA
                    or value['targets']!=expected['targets'] or len(value['targets'])!=4):
                    raise ValueError('Exact original committed Range source and four target identities')
                # Original prospective label is provenance; this new experiment
                # remains previously exposed development, never a new holdout.
                for item in value['targets']:
                    if (type(item) is not dict or set(item)!={'name','bytes','sha256'}
                        or type(item['bytes']) is not int or not 0<=item['bytes']<=32768):
                        raise ValueError('Original bounded four target descriptors')
                    relative(item['name'])
                self.rows.append(value)
            result=tuple(self._payload(i,0,meter) for i in ORDINALS)
            # This verifies only the original text corruption law, without
            # reading image/audio/video targets or deriving an inference mask.
            for p,target in zip(self.public['packets'],result):
                original=bytes(target[1]).decode('utf-8','strict')
                damaged=''.join(c if c.isspace() or j%2==0 else '_' for j,c in enumerate(original))
                if damaged.encode()!=p.memories[0].raw:raise ValueError('Original text corruption law')
            meter.snapshot('training_text_targets_complete',{'targets':result,'gate':self.record()})
            return result
        except BaseException as e:
            self.failed=True;meter.snapshot('target_gate_failed_prefix',{'gate':self.record(),'error':(type(e).__name__,str(e))});raise

    def scoring(self,certificate,meter):
        try:
            if self.failed or self.initial is None or self.final is not None or len(self.values)!=2:
                raise RuntimeError('Training generation/text release followed by one final release')
            self.final=self._seal(certificate,'FINAL_GENERATION')
            meter.snapshot('target_gate_before_complete_scoring',self.record())
            for i in ORDINALS:
                for m in (1,2,3):self._payload(i,m,meter)
            result=tuple(tuple(self.values[i,m] for m in range(4)) for i in ORDINALS)
            if self.target_payload_reads!=8 or self.descriptor_reads!=2:raise ValueError('Exact target source reads')
            meter.snapshot('scoring_targets_complete',{'targets':result,'gate':self.record()})
            return result
        except BaseException as e:
            self.failed=True;meter.snapshot('target_gate_failed_prefix',{'gate':self.record(),'error':(type(e).__name__,str(e))});raise

    def record(self):
        return {'initial_generation_seal':self.initial,'final_generation_seal':self.final,
            'target_descriptor_reads':self.descriptor_reads,'target_payload_reads':self.target_payload_reads,
            'opens':tuple(self.opens),'released':tuple(self.values),'failed':self.failed,
            'inference_input_contains_target':False,'previous_development_exposure':True,
            'not_a_new_unseen_cohort':True,'old_Bank_gate_modified':False,
            'target_postcheck_rereads':0,'retained_consumed_bytes_are_the_evaluated_law':True,
            'target_gate_scope':'scientific process, not operator cross-host staging',
            'operator_preparation':self.admitted['binding']['operator_preparation'],
            'project_wide_zero_target_reads_claimed':False}
