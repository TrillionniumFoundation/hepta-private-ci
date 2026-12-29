"""Once-only7 descriptor/28 payload release after full G and independent R.

The caller must supply n7_admission's actual complete G/R/operator result.
The private window operator and historical CSV exposure remain disclosed.
No training, sample filtering, policy fitting or source retry is provided.
"""
import json
from pathlib import Path
import neural_media_codecs as codec
from modal_recording import cost
from mm4_inputs import file_read
from pe_contract import EPISODES,PARTICIPANTS,digest


def descriptor(value,expected,index,public_row):
    if type(value) is not dict or set(value)!={'row','source','targets','trace','partial_source'}:
        raise ValueError('Original prospective Range target-return structure')
    row,source=value['row'],value['source']
    if (row['id']!=EPISODES[index] or row['participant_id']!=PARTICIPANTS[index]
            or row['candidate_index']!=index or row['experimental_split']!='prospective_frozen_method'
            or row['source_group']!=PARTICIPANTS[index]
            or row['target_or_annotation_visible_to_generator'] is not False
            or source['episode_id']!=row['id'] or source['url']!=row['source_url']
            or source['window_identity']!=public_row['window_identity']
            or digest(source)!=public_row['source_asset_identity']
            or value['targets']!=expected['source_payload_members']):
        raise ValueError('Exact frozen video/window/source and original target descriptors')
    if len(value['targets'])!=4:raise ValueError('Exactly four original modalities')
    for m,item in enumerate(value['targets']):
        if (set(item)!={'name','bytes','sha256'} or item['name']!='private/targets/%d.raw'%m
                or not 0<item['bytes']<=32768):
            raise ValueError('Exact original target name/size, not guessed transported path')
    return {'ordinal':index,'episode_id':row['id'],'source':source,'targets':value['targets'],
        'descriptor_text_supervision_and_trace_exposure_disclosed':True}


class ReleaseOnce:
    def __init__(self,binding,public_binding,admission,recorder):
        from n7_admission import require_target_release
        require_target_release(admission,binding,public_binding)
        self.binding=binding;self.public=public_binding;self.admission=admission;self.recorder=recorder
        self.attempted=False;self.failed=False;self.events=[];self.descriptors=[];self.values={}
        self.descriptor_returns=self.payload_returns=self.decode_returns=0

    def __call__(self):
        if self.attempted or self.failed:raise ValueError('One target release; no retry or cached subset selection')
        self.attempted=True;r=self.recorder
        try:
            r.snapshot('pe7.target.first_source_attempt',{'admission':self.admission,
                'full7_all4arms_generation_and_independent_readback_before_scoring':True,
                'operator_window_preparation_and_historical_CSV_not_reclassified':True})
            for i,expected in enumerate(self.binding['target_rows']):
                self.events.append({'kind':'descriptor_attempt','ordinal':i,'pin':expected['descriptor']})
                raw=r.call('pe7.target.descriptor_read',cost(),file_read,expected['descriptor'],65536)
                self.descriptor_returns+=1
                parsed=r.call('pe7.target.descriptor_parse',cost(),json.loads,raw)
                checked=r.call('pe7.target.descriptor_admission',cost(),descriptor,parsed,expected,i,self.public['rows'][i])
                self.descriptors.append(checked)
                self.events.append({'kind':'descriptor_complete','ordinal':i,'pin':expected['descriptor']})
            for i,expected in enumerate(self.binding['target_rows']):
                for m,source in enumerate(self.descriptors[i]['targets']):
                    actual=expected['payloads'][m]
                    if (set(actual)!={'path','bytes','sha256'}
                            or actual['path']!=str(Path(expected['files_root'])/'targets'/('%d.raw'%m))
                            or {k:actual[k] for k in ('bytes','sha256')}!={k:source[k] for k in ('bytes','sha256')}):
                        raise ValueError('Explicit source-member to transported-file byte identity')
                    self.events.append({'kind':'payload_attempt','ordinal':i,'mode':m,'pin':actual})
                    raw=r.call('pe7.target.payload_read',cost(),file_read,actual,32768);self.payload_returns+=1
                    value=r.call('pe7.target.original_decode',cost(decode=1),codec.decode,m,raw);self.decode_returns+=1
                    if type(value) is not tuple or len(value)!=3 or value[0] is not True:
                        raise ValueError('Complete original target decoder return')
                    self.values[i,m]=value
                    self.events.append({'kind':'payload_complete','ordinal':i,'mode':m,'pin':actual})
            law=digest({'schema':'ndu.modal4.n7.actual-target-law.v2',
                'model_freeze_identity':self.binding['model_freeze_identity'],
                'episodes':EPISODES,'observation_identities':self.admission['observation_identities'],
                'original_descriptor_pins':tuple(x['descriptor'] for x in self.binding['target_rows']),
                'original_payload_pins':tuple(x['source_payload_members'] for x in self.binding['target_rows']),
                'hard_quality_source':'pinned natural400_media.exact_reward'})
            result={'targets':tuple(tuple(self.values[i,m] for m in range(4)) for i in range(7)),
                'target_law_identity':law,'source_reads':{'descriptors':7,'payloads':28,'decodes':28},
                'observation_identities':self.admission['observation_identities'],
                'test_training_updates_or_filtering':0,'operator_IO_is_separate':True}
            r.snapshot('pe7.target.complete_source_return_before_counts',result)
            if (self.descriptor_returns,self.payload_returns,self.decode_returns)!=(7,28,28):
                raise ValueError('Complete once-only7/28/28 scientific target matrix')
            return result
        except BaseException as exc:
            self.failed=True
            r.snapshot('pe7.target.failed_prefix',{'record':self.record(),'partial_returns':self.values,
                'error':(type(exc).__name__,str(exc))})
            raise

    def record(self):
        return {'attempted':self.attempted,'failed':self.failed,'events':tuple(self.events),
            'descriptor_returns':self.descriptor_returns,'payload_returns':self.payload_returns,
            'decode_returns':self.decode_returns,'source_retries':0,'source_postcheck_rereads':0,
            'scope':'This normal scoring stage; prior operator and archive-integrity IO remains separate.'}
