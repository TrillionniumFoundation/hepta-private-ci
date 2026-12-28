"""Per-lane full saved-call joins. No generator/decoder/scorer/CE is rerun."""
from collections import Counter
import struct
import gh_io as io
from gc_saved_relations import project,words,node
from tl_saved_relations import value_pin,emitted
from ascii94_saved_scores import text_table,joint_table

ASCII=tuple(range(33,127))
REP='ndu.active-mask.lossless-stencil-and-dense-tuple.v1'


class Node:
    def __init__(self,gate,identity,key):
        self.gate,self.identity,self.key=gate,identity,key
        self.entries={};self.objects={};self.counts=Counter();self.bytes=0
        self.pending={};self.high={};self.family=self.score=None
        self.forced_node=None;self.ledger=None

    def ref(self,r,label):
        e=self.entries[r['sequence']]
        self.gate('full94_node_original_six_field_ACK',set(r)=={
            'durable','sequence','sha256','run_identity','representation','phase_id'}
            and r['durable'] is True and r['run_identity']==self.identity
            and r['representation']==REP and r['sha256']==e['sha256']
            and r['phase_id']==e['phase'] and e['label']==label,{'sequence':e['sequence'],'label':label})
        return self.objects[e['sequence']]

    def one(self,label):
        values=[(n,self.objects[n]) for n,e in self.entries.items() if e['label']==label]
        self.gate('one_complete_node_return',len(values)==1,{'label':label,'count':len(values)})
        return values[0]

    def ingest(self,e,v):
        label=e['label'];self.entries[e['sequence']]=e;self.counts[label]+=1
        p=project(v);self.bytes+=len(io.json_bytes(p))
        if self.bytes>16<<20:raise ValueError('Predeclared complete per-node semantic projection cap')
        self.objects[e['sequence']]=p
        if label=='ascii94.anchor_forced_outputs.request':
            if 'forced' in self.pending:raise ValueError('One actual forced-anchor request')
            self.pending['forced']=v['args'];self.forced_node=node(v['args'][0])
        elif label=='ascii94.anchor_forced_outputs.return':
            actual,support=self.pending.pop('forced');pos=support['position']
            lo=(pos*257+33)*8;hi=(pos*257+127)*8
            a=actual['outputs'][0].tobytes(order='C');b=v[0].tobytes(order='C')
            expected=struct.pack('<d',1.0)+struct.pack('<d',0.0)*93
            self.gate('complete_actual_forced_ASCII33_window',len(v)==4 and a[:lo]==b[:lo]
                and a[hi:]==b[hi:] and b[lo:hi]==expected
                and all(words(x)==words(y) for x,y in zip(actual['outputs'][1:],v[1:])),{})
        elif label=='ascii94.exact_text_quality_table.request':
            self.pending['text_table']=v['args']
        elif label=='ascii94.exact_text_quality_table.return':
            args=self.pending.pop('text_table');text_table(args,v,self.gate)
            self.high['table_args']=project(args);self.high['text_table']=p
        elif label=='ascii94.exact_joint_quality_table.request':
            self.pending['joint_table']=v['args']
        elif label=='ascii94.exact_joint_quality_table.return':
            joint_table(self.pending.pop('joint_table'),v,self.gate);self.high['joint_table']=p
        elif label=='ascii94.complete_family.return':self.family=p
        elif label=='ascii94.complete_scores.return':self.score=p
        elif label in ('ascii94.complete_node_generation_ledger','ascii94.complete_node_scoring_ledger'):
            if self.ledger is not None:raise ValueError('One complete original node ledger')
            self.ledger=v

    def _ledger(self,stage):
        ledger=self.ledger;calls=292 if stage=='generate' else 9
        work={'serialize':97,'decode':97,'visible_check':97,'compose':1} if stage=='generate' else {'decode':4,'visible_check':4}
        expected={k:work.get(k,0) for k in ledger['limits']}
        self.gate('actual_original_node_Recorder_complete',ledger['failed'] is False
            and len(ledger['rows'])==calls and ledger['limits']==ledger['reserved']==ledger['returned_work']==expected
            and ledger['hardware_time_calibrated'] is ledger['target_release_authorized'] is False,{})
        requests=set();returns=set()
        for i,row in enumerate(ledger['rows'],1):
            self.gate('all_node_original_reservations_and_returns',row['id']==i and all(row[k] is True for k in
                ('reservation_accepted','request_retained','operator_entered','returned','return_retained'))
                and row['request_receipt']['sequence']<row['return_receipt']['sequence'],{'call':i})
            q=self.ref(row['request_receipt'],row['label']+':request')
            self.ref(row['return_receipt'],row['label']+':return')
            self.gate('original_node_request_id_and_work',q['id']==i and q['work']==row['work'],{'call':i})
            requests.add(row['request_receipt']['sequence']);returns.add(row['return_receipt']['sequence'])
        self.gate('every_node_Recorder_capture_in_ledger',requests=={
            i for i,e in self.entries.items() if e['label'].endswith(':request')}
            and returns=={i for i,e in self.entries.items() if e['label'].endswith(':return')},{})
        return ledger

    def generation(self):
        endpoint,row,number,stage=self.key
        if stage!='generate' or self.pending or self.family is None or self.score is not None:
            raise ValueError('Complete fresh generation lane only')
        ledger=self._ledger(stage);family=self.family
        _,forced=self.one('ascii94.anchor_forced_outputs.return')
        _,anchor=self.one('ascii94.original_anchor.return')
        _,compose=self.one('ascii94.original_compose:return')
        _,compose_q=self.one('ascii94.original_compose:request')
        support=family['support'];pos=support['position']
        self.gate('one_real_anchor_and_complete_fixed_support',anchor['outputs']==forced==compose_q['args'][1]
            and anchor['emitted']==compose and compose_q['args'][0]['identity']==anchor['packet_identity']
            and anchor['node_identity']==family['node_identity']==self.forced_node['identity']
            and anchor['packet_identity']==family['packet_identity']==support['packet_identity']
            and anchor['support_identity']==support['identity']
            and support['ascii']==ASCII and family['key']==support['key']==self.forced_node['key']
            and family['logical_bundles']==94 and family['logical_payload_references']==376
            and family['actual_serializer_calls']==family['actual_decode_calls']==family['actual_visible_calls']==97
            and family['actual_original_compose_calls']==1 and family['target_reads']==0
            and family['deployment_sampler_implemented'] is False
            and family['anchor_original_emitted']==compose
            and self.ref(family['anchor_original_receipt'],'ascii94.original_anchor.return')==anchor,{})
        if endpoint=='before':
            _,source=self.one('ascii94.input_support.return');_,positions=self.one('ascii94.public_positions.return')
            self.gate('only_input_visible_before_support',source==support and len(positions)==4
                and pos==positions[0] and support['origin_node_identity']==family['node_identity'],{})
        else:self.gate('no_trial_support_reselection',self.counts['ascii94.input_support.return']==0,{})
        rows=ledger['rows'];serial=[];decodes=[];visibles=[]
        for record in rows:
            q=self.ref(record['request_receipt'],record['label']+':request')
            r=self.ref(record['return_receipt'],record['label']+':return')
            if record['label']=='codec.serialize':serial.append((q['args'][0],q['args'][1],r))
            elif record['label']=='codec.decode':decodes.append((q['args'][0],q['args'][1],r))
            elif record['label']=='codec.visible':visibles.append((q['args'][0],q['args'][1],r))
        self.gate('actual_payload_boundary_call_counts',len(serial)==len(decodes)==len(visibles)==97,{})
        mapping=[(i,self.objects[i]) for i,e in self.entries.items() if e['label']=='ascii94.complete_bundle_mapping.return']
        self.gate('complete_ordered_94_mapping_returns',len(mapping)==len(family['outcomes'])==94,{})
        for c,(seq,value),item in zip(ASCII,mapping,family['outcomes']):
            decoded=value['text_decoded'];raw=value['text_payload'];anchor_text=compose['decoded'][0]
            self.gate('each_retained_payload_mapping',value['ascii']==c and item['value']==value
                and self.ref(item['receipt'],'ascii94.complete_bundle_mapping.return')==value
                and self.ref(value['original_numeric_anchor'],'ascii94.original_anchor.return')==anchor
                and value['payload_pins']==(raw,*compose['payloads'][1:])
                and decoded[0] is True and decoded[1][pos]==c and decoded[1][:pos]==anchor_text[1][:pos]
                and decoded[1][pos+1:]==anchor_text[1][pos+1:]
                and decoded[2]=='ok' and len(decoded[1])==len(anchor_text[1]),{'ascii':c})
            # The same serialized bytes and complete original decode/visible
            # returns must occur in the original Recorder. No codec replay.
            sx=[x for x in serial if x[0]==0 and x[2]==raw]
            dx=[x for x in decodes if x[0]==0 and x[1]==raw and x[2]==decoded]
            vx=[x for x in visibles if x[1]==decoded]
            self.gate('actual_text_serialized_decoded_and_visible',len(sx)==len(dx)==len(vx)==1
                and sx[0][1]==decoded[1],{'ascii':c})
        self.gate('all_numeric_payloads_are_original_anchor',all(
            len([x for x in serial if x[0]==m and x[2]==compose['payloads'][m]])==1
            and len([x for x in decodes if x[0]==m and x[1]==compose['payloads'][m] and x[2]==compose['decoded'][m]])==1
            for m in (1,2,3)),{})
        return {'key':self.key,'run_identity':self.identity,'family':family,'node':self.forced_node,
            'family_receipt':self._ack('ascii94.complete_family.return'),
            'ledger_receipt':self._ack('ascii94.complete_node_generation_ledger'),
            'complete_ledger':project(ledger),'counts':dict(self.counts),'projection_bytes':self.bytes}

    def scoring(self):
        if self.key[3]!='score' or self.pending or self.score is None or self.family is not None:
            raise ValueError('Complete fresh scoring lane only')
        ledger=self._ledger('score');score=self.score
        _,q=self.one('ascii94.original_hard_reward:request');_,r=self.one('ascii94.original_hard_reward:return')
        _,anchor=self.one('ascii94.original_hard_anchor.return')
        _,tq=self.one('ascii94.exact_text_quality_table.request');_,jq=self.one('ascii94.exact_joint_quality_table.request')
        self.gate('one_real_hard_anchor_and_all_saved_table_dependencies',anchor['original']==r
            and score['original_hard_anchor']==r and self.ref(score['original_hard_anchor_receipt'],
                'ascii94.original_hard_anchor.return')==anchor
            and score['text_table']==self.high['text_table'] and score['joint_table']==self.high['joint_table']
            and jq['args']==(score['text_table'],r['per_modality'][1:],r)
            and score['family_receipt']==anchor['family_receipt']
            and score['generation_receipt']==anchor['generation_receipt']
            and score['release_receipt']==anchor['release_receipt']
            and q['args'][0]['identity']==score['packet_identity']
            and score['original_hard_calls']==1 and score['new_exact_table_calls']==2
            and score['hard_codec_gradient_claimed'] is False, {})
        for mode in range(4):
            ds=[];vs=[]
            for item in ledger['rows']:
                query=self.ref(item['request_receipt'],item['label']+':request')
                returned=self.ref(item['return_receipt'],item['label']+':return')
                if item['label']=='codec.decode' and query['args'][0]==mode:ds.append((query,returned))
                if item['label']=='codec.visible' and query['args'][0]['mode']==mode:vs.append(query)
            self.gate('four_original_reward_decodes_and_visible_checks',len(ds)==len(vs)==1
                and ds[0][0]['args'][1]==q['args'][1]['payloads'][mode]
                and ds[0][1]==q['args'][1]['decoded'][mode]==vs[0]['args'][1],{'mode':mode})
        return {'key':self.key,'run_identity':self.identity,'scores':score,'anchor_request':q,
            'table_request':tq,'score_receipt':self._ack('ascii94.complete_scores.return'),
            'ledger_receipt':self._ack('ascii94.complete_node_scoring_ledger'),
            'complete_ledger':project(ledger),'counts':dict(self.counts),'projection_bytes':self.bytes}

    def _ack(self,label):
        seq,_=self.one(label);e=self.entries[seq]
        return {'durable':True,'sequence':seq,'sha256':e['sha256'],'run_identity':self.identity,
                'representation':REP,'phase_id':e['phase']}
