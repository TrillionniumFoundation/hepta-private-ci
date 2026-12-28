"""Independent complete CAS scan, request pairing and saved payload seals."""
from collections import Counter
import re
from reader_io import require, pin, decode, exact
from saved_tools import fields, get, public, words, same
from native_saved import NativeSaved

LOWER=re.compile(r'^hard_lower\.[0-9a-f]{64}\.(text|numeric[123]|joint)\.(request|return|failure)$')
PHASES={'joint':('joint_before_hard','joint_after_hard'),
        'direct':('direct_before_hard','direct_after_hard')}
EXPECTED={'inputs':65,'checkpoint':61,'joint_before_hard':1491,'joint_after_hard':1491,
          'direct_before_hard':749,'direct_after_hard':749}
WORK=('input','initial','readout','head4','actor','kernel','q_step','actuator','scalar_multiply',
      'scalar_add','tanh','sigmoid','critic','routing_policy','serialize','decode','visible_check','compose')

class ArmSaved:
    def __init__(self,evidence,observe,checkpoint):
        self.evidence=evidence;self.arm=evidence.arm;self.observe=observe;self.checkpoint=checkpoint
        self.labels={};self.emitted={};self.closures={};self.cache_requests=[];self.exports=[]
        self.cache_values=[];self.providers=[];self.array_returns=[];self.payloads={}
        self.native=NativeSaved(self.arm,observe);self.recorder={};self.stacks={};self.reserved={}
        self.request_counts={};self.pairs=[];self.lower_pending=[];self.lower=Counter();self.lower_pairs=[]
        self.validations={};self.visits=0

    def selected(self,label,index=0,path=()):
        choices=self.labels.get(label,[])
        require(type(index) is int and 0<=index<len(choices),'present exact saved label '+label)
        entry=choices[index];_,view=self.evidence.graph(entry)
        try:return get(view,*path) if path else view.materialize()
        finally:view.close()

    def count(self,label):return len(self.labels.get(label,[]))

    def scan(self):
        ev=self.evidence;raw_bytes=ev.verify_all_blobs(self.observe)
        registered={'evidence/INDEX.json'}|{'evidence/blobs/'+key+'.zlib' for key in ev.blobs}
        for entry in ev.entries:
            self.checkpoint();_,view=ev.graph(entry)
            try:
                report=view.validate()
                self.observe({'kind':'complete_original_graph','entry':entry,'returned':report})
                require(report.get('passed') is True,'all original typed graph nodes/pools/aliases')
                self.validations[entry['sequence']]=report;self.visits+=report['visits']
                self.labels.setdefault(entry['label'],[]).append(entry)
                self._consume(entry,view,fields(view))
            except BaseException as error:
                self.observe({'kind':'failed_graph_prefix','entry':entry,
                              'error':{'type':type(error).__name__,'message':str(error)}})
                raise
            finally:view.close()
            registered.add('evidence/entries/'+entry['name'])
        require(all(not x for x in self.stacks.values()) and not self.lower_pending,
                'no unmatched Recorder or lower-inner request')
        self._seals(registered)
        for item in ev.index['comparisons']:
            raw=ev.archive.member('evidence/'+item['name'],32<<20)
            require(exact(pin(raw),{k:item[k] for k in ('bytes','sha256')}),'original word comparison bytes')
            comparison=decode(raw)
            self.observe({'kind':'saved_original_comparison','descriptor':item,'original':comparison})
            sequence=comparison['entry']['sequence']
            require(exact(comparison['entry'],ev.entries[sequence-1]) and comparison['passed'] is True
                    and comparison['typed_readback']['passed'] is True,'original exact-word comparison and entry')
            require(exact(comparison['typed_readback'],self.validations[sequence]),'independent complete typed counts')
            registered.add('evidence/'+item['name'])
        actual={name for name in ev.archive.inventory if name.startswith('evidence/')}
        require(actual==registered,'no unindexed or omitted evidence file')
        native=self.native.finish()
        counts={'logical_captures':len(ev.entries),'recorder_by_phase':self.recorder,
                'lower_inner':dict((k,self.lower[k]) for k in ('request','return','failure')),
                'terminal_returns':len(self.providers),
                'native_commands':{k:self.native.commands[k] for k in ('HELLO','LINEARIZE','VJP','QUIT')},
                'native_returns':{k:self.native.returns[k] for k in ('HELLO','LINEARIZE','VJP','QUIT')},
                'native_operations':dict(self.native.operations)}
        for name,value in counts.items():require(exact(public(value),ev.index['counts'][name]),'recount original '+name)
        phases=('inputs','checkpoint')+PHASES[self.arm]
        require(set(self.recorder)==set(phases) and all(self.recorder[p]=={'request':EXPECTED[p],'return':EXPECTED[p]}
                for p in phases),'complete fixed Recorder matrix')
        expected_lower=180 if self.arm=='joint' else 20
        require(counts['lower_inner']=={'request':expected_lower,'return':expected_lower,'failure':0}
                and len(self.providers)==(36 if self.arm=='joint' else 4),'40 providers and200 inner operations across arms')
        require(len(self.exports)==3 and len(self.cache_requests)==len(self.cache_values)==2,'exact historical-export/cache counts')
        require(same(self.cache_values[0],self.cache_values[1]),'same immutable already exposed target return reused')
        require(len(self.payloads)==(384 if self.arm=='joint' else 256),'all actual hard payload words indexed')
        result={'arm':self.arm,'counts':counts,'unique_raw_bytes':raw_bytes,'full_graph_visits':self.visits,
                'typed_graphs':len(ev.entries),'payloads':len(self.payloads),'native':native,
                'all_graphs_and_all_payloads_checked':True,'new_model_native_codec_score_target_calls':0}
        self.observe({'kind':'complete_independent_arm_counts','returned':result})
        return result

    def _consume(self,e,view,names):
        label=e['label'];phase=e['phase'];number=e['sequence']
        if label.endswith(':request') or label.endswith(':return'):
            suffix=label.rsplit(':',1)[1];name=label.rsplit(':',1)[0]
            counts=self.recorder.setdefault(phase,{'request':0,'return':0});counts[suffix]+=1
            stack=self.stacks.setdefault(phase,[])
            if suffix=='request':
                require(set(names)=={'id','args','kwargs','work','reserved'},'complete Recorder request fields')
                ident=get(view,'id');work=get(view,'work');reserved=get(view,'reserved')
                expected=self.request_counts.get(phase,0)+1
                require(type(ident) is int and ident==expected and set(work)==set(reserved)==set(WORK),
                        'Recorder IDs and all18 exact resource dimensions')
                before=self.reserved.setdefault(phase,dict.fromkeys(WORK,0))
                require(all(type(work[k]) is int and work[k]>=0 and type(reserved[k]) is int
                        and reserved[k]==before[k]+work[k] for k in WORK),'original reservation sum before entry')
                self.reserved[phase]=reserved;self.request_counts[phase]=ident
                stack.append({'label':name,'entry':e,'id':ident,'work':work})
            else:
                require(bool(stack) and stack[-1]['label']==name,'complete nested request/return matching')
                request=stack.pop();pair={'request':request,'return':e};self.pairs.append(pair)
                self.observe({'kind':'actual_Recorder_pair','originals':pair})
        match=LOWER.fullmatch(label)
        if match:
            kind,suffix=match.groups();self.lower[suffix]+=1
            if suffix=='request':self.lower_pending.append(e)
            elif suffix=='return':
                require(bool(self.lower_pending) and self.lower_pending[-1]['label'][:-7]==label[:-6],
                        'original lower kernel request/return label')
                self.lower_pairs.append({'request':self.lower_pending.pop(),'return':e,'kernel':kind})
            else:raise ValueError('Successful fixed actual cannot contain lower failure')
        if 'modal_returns' in names and 'terminal_definition_identity' in names:
            selected={key:get(view,key) for key in ('value','qualities','output_identity','packet_identity',
                'terminal_definition_identity','ordinary_derivative','hard_gradient','new_target_reads',
                'new_model_codec_native_DP_calls','lower_bound_at_exact_saved_F64_inputs','entire_IEEE_graph_bound_claimed')}
            modal=tuple(get(view,'modal_returns',i,'value') for i in range(4))
            require(same(selected['value'],get(view,'joint_return','value')) and same(selected['qualities'],modal)
                    and selected['ordinary_derivative'] is True and selected['hard_gradient'] is False
                    and selected['new_target_reads']==selected['new_model_codec_native_DP_calls']==0
                    and selected['lower_bound_at_exact_saved_F64_inputs'] is True
                    and selected['entire_IEEE_graph_bound_claimed'] is False,'saved provider fields and actual lower scope')
            self.providers.append({'entry':e,'value':selected})
            self.observe({'kind':'complete_saved_terminal_provider','entry':e,'selected_original':words(selected)})
        if label=='native_original':self.native.accept(e,view.materialize())
        elif label=='modal.complete_hard_output_return':
            value=view.materialize();payloads=value['emitted']['payloads']
            require(type(payloads) is tuple and len(payloads)==4
                    and all(type(x) is bytes and len(x)<=32768 for x in payloads),'all four actual hard output bytes')
            self.emitted[number]={'entry':e,'value':value}
        elif label in ('modal.complete_cohort_generation_seal','mm4.direct.complete_cohort_generation_seal'):
            self.closures[number]={'entry':e,'value':view.materialize()}
        elif label=='paired.targets.cache_request':
            value=view.materialize();receipt=value['request']['generation_receipt']
            require(receipt.get('durable') is True and receipt.get('phase_id')==phase
                    and receipt.get('run_identity')==self.evidence.run_identity and receipt['sequence']<number,
                    'current phase full byte seal before target-cache access')
            self.cache_requests.append({'entry':e,'value':value})
        elif label=='Direct.export.raw_return':
            value=view.materialize()
            require(bool(self.cache_requests) and phase==PHASES[self.arm][0]
                    and number>self.cache_requests[0]['entry']['sequence']
                    and exact(pin(value['bytes']),{k:value['pin'][k] for k in ('bytes','sha256')}),
                    'whole historical export original after first current seal')
            self.exports.append({'entry':e,'value':value})
        elif label=='paired.targets.complete_cache_return':self.cache_values.append(view.materialize())
        elif label=='saved_checkpoint.exact_F64_array:return':self.array_returns.append({'entry':e,'value':view.materialize()})
        elif label.endswith(':failed_prefix') or label=='paired.outer.failed_prefix':
            raise ValueError('Successful original cannot contain failure prefix')

    def _seals(self,registered):
        ev=self.evidence;kind='full' if self.arm=='joint' else 'direct';bundles=48 if self.arm=='joint' else 32
        phases=PHASES[self.arm];seals=ev.index['counts']['generation_seals']
        require(len(seals)==2 and len(self.closures)==2,'exact BEFORE and AFTER seals')
        for position,seal in enumerate(seals):
            self.checkpoint();record=seal['record'];raw=ev.archive.member('evidence/'+record['name'],32<<20)
            require(exact(pin(raw),{k:record[k] for k in ('bytes','sha256')}),'whole saved payload-readback report')
            report=decode(raw);closed=self.closures[seal['seal_sequence']];e=closed['entry'];value=closed['value']
            phase=phases[position]
            require(e['phase']==seal['phase_id']==report['phase_id']==phase and report['run_identity']==ev.run_identity
                    and seal['kind']==report['kind']==kind and report['schema']=='ndu.modal4.payload-readback.v1'
                    and report['verified'] is True and value['target_reader_called'] is False
                    and value['bundles']==seal['bundles']==report['bundles']==bundles
                    and value['payloads']==seal['payloads']==report['payloads']==4*bundles,
                    'exact full192/Direct128 saved before-release closure')
            require(type(value['rows']) is tuple and len(value['rows'])==2,'both actual development rows')
            inventory=[];complete=[];used=set()
            for row_index,row in enumerate(value['rows']):
                md=row['metadata'];refs=md['complete_return_receipts'];frames=md['frame_identities']
                require(len(refs)==len(frames)==bundles//2,'all row bundles')
                keys=[]
                for receipt,(key,frame) in zip(refs,frames):
                    seq=receipt['sequence'];require(seq not in used,'one actual emitted return per bundle');used.add(seq)
                    saved=self.emitted[seq];entry=saved['entry'];actual=saved['value']
                    require(seq<e['sequence'] and receipt['durable'] is True
                            and receipt['sha256']==entry['sha256'] and receipt['phase_id']==entry['phase']==phase
                            and receipt['run_identity']==ev.run_identity and actual['frame_identity']==frame
                            and actual['emitted']['observation_identity']==md['packet_identity'],
                            'all actual payloads join the same old frame/input/current seal')
                    items=tuple({'key':key,'mode':mode,**pin(payload)} for mode,payload in enumerate(actual['emitted']['payloads']))
                    require(same(items,tuple(x for x in md['payloads'] if x['key']==key)),'all4 exact metadata payload pins')
                    for mode,payload in enumerate(actual['emitted']['payloads']):
                        identity=(phase,row_index,key,mode);require(identity not in self.payloads,'unique actual logical payload')
                        self.payloads[identity]=payload
                    inventory.extend({'row_identity':row['row_identity'],**item} for item in items)
                    complete.append(entry);keys.append(key)
                expected={('static',i) for i in range(16)}
                if kind=='full':expected|={('paid',m,s) for m in range(4) for s in (-1,1)}
                require(len(keys)==len(set(keys)) and set(keys)==expected,'fixed real48/32 bundle key table')
            require(exact(public(inventory),report['payload_inventory']) and len(complete)==bundles
                    and exact([x['entry'] for x in report['complete_returns']],complete),'all actual payload bytes and report bindings')
            for returned,entry in zip(report['complete_returns'],complete):
                actual=self.emitted[entry['sequence']]['value']
                require(exact(returned['typed'],self.validations[entry['sequence']])
                        and returned['frame_identity']==actual['frame_identity'] and returned['output_identity']==actual['output_identity'],
                        'original seal independent graph and owner identities')
            matches=[x for x in self.cache_requests if x['value']['request']['generation_receipt']['sequence']==e['sequence']]
            require(len(matches)==1,'one cache use for each fresh complete seal')
            used_receipt=matches[0]['value']['request']['generation_receipt'];p=used_receipt['payload_readback']
            require(used_receipt['sha256']==e['sha256'] and exact(p['record'],record)
                    and p['phase_id']==phase and p['kind']==kind and p['verified'] is True
                    and p['bundles']==bundles and p['payloads']==4*bundles,'target cache consumed this exact full readback')
            self.observe({'kind':'complete_seal_join','entry':e,'report':record,'payload_inventory':public(inventory),
                          'no_target_or_codec_read':True})
            registered.add('evidence/'+record['name'])
