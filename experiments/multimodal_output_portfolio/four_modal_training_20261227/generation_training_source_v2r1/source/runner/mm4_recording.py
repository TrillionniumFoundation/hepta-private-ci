"""Per-phase durable retainer; unchanged core ABI, no guessed or pending ACK.

All logical parts are flushed and read back before returning durable=True.
This source-only adapter is for bounded research, not irreversible actions.
"""
import re,time
from pathlib import Path
from actor72_io import save,record
from n4_retention import Store
from n4_return_pack import PURE_PROFILE,FILE,admit_group_checkpoint
from mm4_typed import Encoder,admitted_classes
from mm4_readback import Session,read_all,verify_payload_seal

SEALS={'full':'modal.complete_cohort_generation_seal','direct':'mm4.direct.complete_cohort_generation_seal'}
COMPLETE={'full':'modal.complete_endpoint_return_before_checks','direct':'mm4.direct.complete_endpoint_return_before_checks'}
TARGET_REQUESTS={'modal.target_release:request','mm4.direct.target_cache_release:request'}
MAX_LOGICAL=8192

def sha(value):return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None

def check_binding(admission,kind,source_sha):
    if kind=='training':
        # Inputs/summary are source-bound IO, not a claim that yet-unreturned
        # observations/owners have already passed admission.
        if (type(admission) is not dict or admission.get('source_manifest_sha256')!=source_sha
            or type(admission.get('declared_work')) is not dict):
            raise ValueError('Source-bound auxiliary phase and prior work vector')
        work=admission['declared_work']
        if not work or any(type(k) is not str or type(v) is not int or v<0 for k,v in work.items()):
            raise ValueError('Complete nonnegative prior auxiliary work vector')
        return
    required={'cohort_identity','observation_identities','base_identity','actuator_identity',
              'actuator_source_manifest_sha256','source_manifest_sha256'}
    if kind=='full':required|={'kernel_identity','critic_identity'}
    if type(admission) is not dict or not required.issubset(admission):
        raise ValueError('Complete independently admitted phase binding')
    if any(not sha(admission[k]) for k in required-{'observation_identities'}):
        raise ValueError('Frozen complete source/owner identities')
    if admission['source_manifest_sha256']!=source_sha:raise ValueError('Current real producer source')
    ids=admission['observation_identities']
    if type(ids) is not tuple or len(ids)!=2 or len(set(ids))!=2 or not all(map(sha,ids)):
        raise ValueError('Exact ordered fixed development N2 observations')

class PhaseRetention:
    def __init__(self,root,*,phase_id,kind,seconds,raw_cap,source_manifest_sha256,admission,classes=None,split_role=None):
        if (kind not in ('full','direct','training') or type(phase_id) is not str
            or re.fullmatch('[a-z][a-z0-9_]{0,47}',phase_id) is None or not sha(source_manifest_sha256)):
            raise ValueError('Frozen named separate phase/profile')
        if split_role not in (None,'generation_only','score_saved') or (split_role is not None and kind!='full'):
            raise ValueError('Explicit generation/score split belongs only to full kind')
        check_binding(admission,kind,source_manifest_sha256)
        self.root=Path(root)
        if not self.root.is_absolute() or self.root.is_symlink():raise ValueError('Owned absolute phase root')
        self.root.mkdir(parents=False,exist_ok=False)
        self.phase_id,self.kind,self.source_sha=phase_id,kind,source_manifest_sha256
        self.split_role=split_role;self.saved_generation=None
        self.admission=dict(admission);self.classes=admitted_classes() if classes is None else classes
        self.store=Store(self.root/'records',pure_profile=PURE_PROFILE,seconds=seconds,raw_cap=raw_cap)
        self.entries=[];self.stack=[];self.pending_calls={};self.first_failure=None
        self.failed=False;self.closed=False;self.close_attempted=False;self.close_error=None;self.reference=None
        self.payload_seal=None;self.complete_comparison=None;self.target_requests=0;self.native_count=0
        self.expected_work=(dict(admission['declared_work']) if 'declared_work' in admission else None)
        self.predeclared_seen=False
        self.started=time.monotonic();self.capture_cpu=0.0;self.capture_wall=0.0
        entry,_=self._capture('mm4.phase_admission',{'phase_id':phase_id,'kind':kind,'binding':admission,
            'seconds':seconds,'raw_cap':raw_cap,'split_role':split_role,'logical_durability':'all parts+manifest flushed before ACK',
            'external_source_environment_and_authorization_required':True},'adapter_metadata')
        entry['ack_returned']=True
        if split_role=='score_saved':
            from mm4_artifacts import require_saved_generation
            self.saved_generation=require_saved_generation(admission.get('saved_generation'),admission)
            self.payload_seal=self.saved_generation['payload_readback']
            save(self.root/'INHERITED_PAYLOAD_READBACK.original.json',self.payload_seal)

    def before_compute(self):
        if self.failed or self.closed:raise RuntimeError('No compute after failure or close')
        self.store.gate()

    def _pin(self,name):
        d=self.store.capture_descriptor(name)
        if d is None or not d['recorded']:raise ValueError('Actual recorded part')
        r=d['receipt']
        return {'name':name,'frame_sequence':d['frame_sequence'],'capture_sequence':self.store.capture_sequence,
                'manifest_sha256':r['manifest_sha256'],'frame_sha256':r['sha256']}

    def _fail(self,stage,error,entry=None):
        self.failed=True
        row={'stage':stage,'error':{'type':type(error).__name__,'message':str(error)},
            'logical_sequence':None if entry is None else entry['sequence'],
            'physical_frontier':self.store.writer.frontier()}
        if self.first_failure is None:self.first_failure=row
        if entry is not None:entry['error']=row['error']
        try:
            p=self.root/'FIRST_FAILURE.json'
            if not p.exists():save(p,self.first_failure)
        except BaseException as e:row['additional_failure_retention_error']=repr(e)

    def _capture(self,label,value,role,call_id=None):
        if self.closed or type(label) is not str or len(label)>160:raise ValueError('Open bounded actual label')
        if len(self.entries)>=MAX_LOGICAL:raise ValueError('Logical return count bound')
        seq=len(self.entries)+1
        entry={'sequence':seq,'label':label,'role':role,'call_id':call_id,
            'recorded':False,'data_durable':False,'ack_returned':False,'capture':None,'parts':[]}
        self.entries.append(entry);wall,cpu=time.monotonic(),time.process_time()
        def part(value):
            name='logical_%06d_part_%03d'%(seq,len(entry['parts']))
            self.store.capture(name,value,completed_call={'phase':self.phase_id,'role':'logical_fragment',
                'logical_sequence':seq,'source_role':role,'label':label,'call_id':call_id})
            pin=self._pin(name);entry['parts'].append(pin);return pin
        try:
            graph=Encoder(seq,part,self.classes).encode(value);name='logical_%06d_complete'%seq
            envelope={'schema':'ndu.modal4.logical-return.v1','sequence':seq,'label':label,'role':role,'graph':graph}
            self.store.capture(name,envelope,completed_call={'phase':self.phase_id,'role':'logical_complete',
                'logical_sequence':seq,'source_role':role,'label':label,'call_id':call_id})
            entry['capture']=self._pin(name);entry['recorded']=True
            self.store.flush('actual_logical_return_%06d'%seq)
            if not all(self.store.capture_descriptor(p['name'])['durable'] for p in (*entry['parts'],entry['capture'])):
                raise ValueError('All parts and manifest require actual durable ACK')
            entry['data_durable']=True
            receipt={'durable':True,'sequence':seq,'sha256':entry['capture']['manifest_sha256'],
                'phase_id':self.phase_id,'capture':name,'physical_frame':entry['capture']['frame_sequence']}
            return entry,receipt
        except BaseException as error:self._fail('logical_capture',error,entry);raise
        finally:
            self.capture_wall+=time.monotonic()-wall;self.capture_cpu+=time.process_time()-cpu

    def _prefix(self,label):
        self.store.flush(label)
        observed=self.store.writer.verify_all()
        marker=self.store._checkpoint_document('hepta.pure-group-readback-checkpoint.v4')
        admit_group_checkpoint(marker)
        if observed!={k:marker['file'][k] for k in ('bytes','sha256')}:
            raise ValueError('Writer complete prefix identity')
        filename=label+'_ACK.original.json';pin=save(self.root/filename,marker)
        return Session(self.store.root,marker=marker,marker_pin={'name':filename,**pin})

    def _generation_boundary(self,value,entry,receipt):
        if self.split_role=='score_saved':raise ValueError('Saved score phase cannot fabricate a second generation seal')
        if self.payload_seal is not None:raise ValueError('One actual generation seal per phase')
        session=self._prefix('GENERATION')
        try:
            view=session.view(entry)
            try:view.validate();view.compare_original(value,self.classes)
            finally:view.close()
            report=verify_payload_seal(session,self.entries,value,phase_id=self.phase_id,
                                      kind=self.kind,admission=self.admission)
        finally:session.close()
        report['seal_sequence']=entry['sequence']
        pin=save(self.root/'PAYLOAD_READBACK.json',report)
        self.payload_seal=report
        receipt['payload_readback']={'schema':'ndu.modal4.payload-readback.v1',
            'phase_id':self.phase_id,'kind':self.kind,'bundles':report['bundles'],
            'payloads':report['payloads'],'verified':True,
            'record':{'name':'PAYLOAD_READBACK.json',**pin}}

    def _compare_complete(self,value,entry):
        if self.complete_comparison is not None:raise ValueError('One complete endpoint original')
        session=self._prefix('COMPLETE_RETURN')
        try:
            view=session.view(entry)
            try:
                validation=view.validate();comparison=view.compare_original(value,self.classes)
            finally:view.close()
            report={'schema':'ndu.modal4.complete-return-equality.v1','sequence':entry['sequence'],
                'capture':entry['capture'],'typed_readback':validation,'comparison':comparison,
                'journal_prefix':{'bytes':session.index['bytes'],'sha256':session.index['sha256']}}
        finally:session.close()
        pin=save(self.root/'COMPLETE_RETURN_EQUALITY.json',report)
        self.complete_comparison={**report,'file':{'name':'COMPLETE_RETURN_EQUALITY.json',**pin}}

    def retain(self,envelope):
        if type(envelope) is not dict or set(envelope)!={'label','value'}:
            raise TypeError('Original Recorder retention envelope')
        label,value=envelope['label'],envelope['value']
        if type(label) is not str:raise TypeError('Actual named return label')
        role='request' if label.endswith(':request') else 'return' if label.endswith(':return') else 'core_snapshot'
        call_id=self.stack[-1][0] if role=='return' and self.stack else None
        entry,receipt=self._capture(label,value,role,call_id)
        try:
            if role=='request':
                if (type(value) is not dict or set(value)!={'id','args','kwargs','work','reserved'}
                    or type(value['id']) is not int or value['id'] in self.pending_calls):
                    raise ValueError('Exact unique request fields after capture')
                rid=value['id'];entry['call_id']=rid
                self.pending_calls[rid]=label[:-8];self.stack.append((rid,label[:-8]))
                if label in TARGET_REQUESTS:
                    self.target_requests+=1
                    if (self.split_role=='generation_only' or self.payload_seal is None
                        or not self.payload_seal['verified'] or self.target_requests!=1):
                        raise ValueError('Typed192/128 byte seal before target/cache entry')
                self.before_compute()
            elif role=='return':
                if not self.stack or self.stack[-1][1]!=label[:-7]:
                    raise ValueError('Nested actual request/return order differs')
                self.stack.pop()
            if label==SEALS.get(self.kind):self._generation_boundary(value,entry,receipt)
            if label in ('modal.endpoint_predeclared_inputs','mm4.direct.predeclared'):
                observed_work=dict(value['expected_work'])
                if self.predeclared_seen or (self.expected_work is not None and self.expected_work!=observed_work):
                    raise ValueError('One exact matching preregistered endpoint work vector')
                self.predeclared_seen=True;self.expected_work=observed_work
            complete_label=('mm4.stage_a.complete_generation_return' if self.split_role=='generation_only'
                else COMPLETE.get(self.kind))
            if label==complete_label:self._compare_complete(value,entry)
            if 'failed_prefix' in label:self.failed=True
            entry['ack_returned']=True;return receipt
        except BaseException as error:self._fail('before_callback_ACK',error,entry);raise

    def native_retain(self,value):
        self.native_count+=1
        entry,receipt=self._capture('mm4.native_original',value,'native')
        if self.kind!='full' or self.split_role=='generation_only' or self.native_count>39:
            error=ValueError('Native callback outside fixed full endpoint39')
            self._fail('native_count',error,entry);raise error
        entry['ack_returned']=True;return receipt

    def note_failure(self,error):
        """Wrapper marks its original exception; never retry/relabel science."""
        self._fail('wrapper_exception',error)

    def close(self,recorder=None,*,expected_named=None):
        if self.close_attempted:
            if self.close_error is not None:raise RuntimeError('Previous close failed; no retry') from self.close_error
            return self.reference
        self.close_attempted=True;failure=None;close=None;ledger=None;readback=None
        try:
            if recorder is None or not callable(getattr(recorder,'record',None)):
                raise TypeError('Actual original Recorder ledger required')
            ledger=recorder.record()
            if expected_named is None:
                expected_named=({'generation_only':1028,'score_saved':463}.get(self.split_role)
                    if self.split_role else {'full':1491,'direct':749}.get(self.kind))
            if type(expected_named) is not int or not 1<=expected_named<=4096:
                raise ValueError('Predeclared exact phase named-call count')
            expected_work=self.expected_work
            if self.kind=='training' and expected_work!=ledger['limits']:
                raise ValueError('Actual auxiliary Recorder limits differ from prior binding')
            if expected_work is None:raise ValueError('Original preregistered expected work absent')
            e,_=self._capture('mm4.actual_final_ledger',ledger,'adapter_metadata');e['ack_returned']=True
            close=self.store.close()
            if self.failed or self.stack or ledger['failed']:
                raise RuntimeError('Failure/open-call prefix cannot become a successful phase')
            if (close['status']!='ACKNOWLEDGED_COMPLETE' or close['error'] is not None
                or close['pending_capture_names'] or close['failed_frames_recorded']
                or close['captures_recorded']!=close['captures_durable']
                or close['frontier']['completed_frames']!=close['frontier']['durable_frames']):
                raise ValueError('Exact complete physical durable frontier')
            readback=read_all(self.store.root,tuple(self.entries),phase_id=self.phase_id,kind=self.kind,
                ledger=ledger,expected_named=expected_named,expected_work=expected_work,
                payload_seal=self.payload_seal,complete_comparison=self.complete_comparison,
                split_role=self.split_role,saved_generation=self.saved_generation)
            rbpin=save(self.root/'COMPLETE_TYPED_READBACK.json',readback)
            index={'schema':'ndu.modal4.logical-return-index.v1','phase_id':self.phase_id,
                'entries':self.entries,'actual':{'requested_logical':len(self.entries),
                    'recorded':sum(e['recorded'] for e in self.entries),
                    'data_durable':sum(e['data_durable'] for e in self.entries),
                    'callback_ACK_returned':sum(e['ack_returned'] for e in self.entries)}}
            ip=save(self.root/'LOGICAL_INDEX.json',index);cp=record(self.store.root/'GROUP_CLOSE.json',8<<20)
            self.reference={'schema':'ndu.modal4.phase-reference.v1','phase_id':self.phase_id,'kind':self.kind,
                'source_manifest_sha256':self.source_sha,'phase_root':str(self.root),'split_role':self.split_role,
                'logical_index':{'name':'LOGICAL_INDEX.json',**ip},
                'group_close':{'name':'records/GROUP_CLOSE.json',**cp},
                'readback':{'name':'COMPLETE_TYPED_READBACK.json',**rbpin},
                'journal':{'name':'records/'+FILE,**readback['journal']},
                'counts':{'named_calls':expected_named,'logical_returns':len(self.entries),
                    'physical_captures':readback['physical_captures'],'frames':readback['frames'],
                    'native_callbacks':self.native_count,'work':ledger['returned_work']},
                'payload_seal':None if self.payload_seal is None else {
                    'name':('INHERITED_PAYLOAD_READBACK.original.json' if self.split_role=='score_saved' else 'PAYLOAD_READBACK.json'),
                    **record(self.root/('INHERITED_PAYLOAD_READBACK.original.json' if self.split_role=='score_saved' else 'PAYLOAD_READBACK.json'),16<<20)},
                'saved_generation':self.saved_generation,'storage_success_only':True,'actual_source_process_normal_and_archives_still_required':True}
            save(self.root/'PHASE_REFERENCE.json',self.reference)
            return self.reference
        except BaseException as error:
            failure=error;self.close_error=error;self._fail('phase_close',error);raise
        finally:
            if not self.store.close_attempted:
                try:close=self.store.close()
                except BaseException as error:
                    self._fail('failure_prefix_store_close',error)
                    if failure is None:self.close_error=error;raise
            self.closed=True
            prefix={'schema':'ndu.modal4.final-prefix.v1','phase_id':self.phase_id,
                'failed':self.failed,'first_failure':self.first_failure,'entries':self.entries,
                'open_calls':self.stack,'ledger':ledger,'close':self.store.close_report,
                'capture_wall_seconds':self.capture_wall,'capture_cpu_seconds':self.capture_cpu,
                'wall_seconds':time.monotonic()-self.started,
                'timing':self.store.timing_report(),'normal_success_not_inferred':True}
            try:save(self.root/'FINAL_PREFIX.json',prefix)
            except BaseException as error:
                self.failed=True;self.close_error=self.close_error or error
                if failure is None:raise
