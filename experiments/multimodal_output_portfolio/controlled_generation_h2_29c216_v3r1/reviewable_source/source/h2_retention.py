"""Whole bounded typed returns; a durable ACK follows all original bytes."""
from pathlib import Path
import re,time,zlib
from mm4_typed import Encoder,GraphView,admitted_classes
from hl_retention import RetainedView
import h2_io as io
import h2_qualification_contract as Q

class Store(RetainedView):
    def __init__(self,root,*,run_identity):
        self.root=io.directory(root,exclusive=True)
        for name in ('blobs','entries','comparisons'):io.directory(self.root/name)
        self.run_identity=io.digest(run_identity);self.phase='admission';self.started=time.monotonic()
        self.blobs={};self.entries=[];self.comparisons=[];self.classes=admitted_classes()
        self.raw_bytes=self.disk_bytes=self.file_count=0;self.closed=False;self.close_started=None
        self.native_operations={};self.native_commands=dict.fromkeys(('HELLO','LINEARIZE','VJP','QUIT'),0)
        self.native_returns=dict(self.native_commands);self.native_terminal=None
        self.native_start_phases=[];self.native_wire_bytes_returned=0
        self.provider_returns=self.raw_ce_returns=self.hard_bundles=self.hard_payloads=0
    def gate(self):
        if self.closed:raise RuntimeError('No work after one retention close')
        deadline=(self.started+Q.MATH_WALL if self.close_started is None else self.close_started+Q.MATH_CLOSE_WALL)
        if time.monotonic()>deadline:raise TimeoutError('Fixed H2 work/close wall limit')
        if self.disk_bytes>Q.EVIDENCE_CAP or self.raw_bytes>Q.RAW_CAP:raise ValueError('Evidence resource cap')
    def compute_gate(self):
        if self.close_started is not None:raise RuntimeError('No native compute during failure preservation')
        self.gate()
    def begin_closing(self):
        if self.closed or self.close_started is not None:raise RuntimeError('One close transition')
        self.close_started=time.monotonic()
    def set_phase(self,phase):
        self.gate()
        if type(phase) is not str or re.fullmatch(r'[a-z0-9_]{1,64}',phase) is None:
            raise ValueError('Bounded explicit phase')
        self.phase=phase
    def _write(self,name,data,*,closing=False):
        if not closing:self.gate()
        io.relative(name)
        maximum=Q.EVIDENCE_CAP if closing else Q.EVIDENCE_CAP-Q.FILE_CAP
        count=Q.EVIDENCE_FILES if closing else Q.EVIDENCE_FILES-1
        if self.disk_bytes+len(data)>maximum or self.file_count>=count:
            raise ValueError('Pre-write disk/file cap, with one complete INDEX reserve')
        p=io.write_file(self.root/name,data,Q.FILE_CAP);self.disk_bytes+=len(data);self.file_count+=1
        return p
    def blob(self,raw):
        self.gate()
        if type(raw) is not bytes or len(raw)>Q.BLOB_CAP:raise ValueError('Whole bounded original pool')
        digest=io.sha(raw)
        if digest in self.blobs:
            if self.blobs[digest]['bytes']!=len(raw):raise ValueError('Content identity collision')
            return dict(self.blobs[digest])
        if self.raw_bytes+len(raw)>Q.RAW_CAP:raise ValueError('Unique raw word byte cap')
        p={**io.pin(raw),'compressed':self._write('blobs/'+digest+'.zlib',zlib.compress(raw,3))}
        self.blobs[digest]=p
        if self.raw(p)!=raw:raise ValueError('Whole compressed return readback')
        self.raw_bytes+=len(raw);return dict(p)
    def emit_part(self,part):
        arrays=[{'dtype':a.dtype.str,'shape':list(a.shape),'raw':self.blob(a.tobytes(order='C'))} for a in part['arrays']]
        value={'schema':part['schema'],'logical_id':part['logical_id'],'part':part['part'],
            'nodes_jsonl':self.blob(part['nodes_jsonl']),'arrays':arrays,
            'byte_values':[self.blob(v) for v in part['byte_values']]}
        return self.blob(io.json_bytes(value))
    def snapshot(self,label,value,*,compare=False):
        self.gate()
        if type(label) is not str or len(label)>256 or len(self.entries)>=Q.MAX_ENTRIES:
            raise ValueError('Finite bounded logical capture')
        sequence=len(self.entries)+1
        graph=Encoder(sequence,self.emit_part,self.classes).encode(value)
        saved={'sequence':sequence,'phase':self.phase,'label':label,'run_identity':self.run_identity,'graph':graph}
        name='%06d.json'%sequence;p=self._write('entries/'+name,io.json_bytes(saved))
        entry={'name':name,'label':label,'phase':self.phase,'sequence':sequence,**p};self.entries.append(entry)
        selected=label in ('h2.complete_node','h2.complete_root_bundle','h2.complete_hard_output',
            'h2.complete_vector_reverse','h2.complete_scalar_forward','H2.COMPLETE_RESULT')
        if compare or selected:
            view=GraphView(graph,self.load_part);report={'entry':entry,'passed':False};error=None
            try:
                report['typed_readback']=view.validate();report['compare_original']=view.compare_original(value,self.classes)
                report['passed']=True
            except BaseException as exc:
                error=exc;report['error']={'type':type(exc).__name__,'message':str(exc)}
            finally:view.close()
            try:
                name='comparisons/%06d.json'%sequence;p=self._write(name,io.json_bytes(report))
                self.comparisons.append({'name':name,**p})
            except BaseException as secondary:
                if error is None:raise
                error.add_note('Comparison retention also failed: '+repr(secondary))
            if error is not None:raise error
        if label.endswith('.terminal.return'):self.provider_returns+=1
        if label.endswith(('.action_CE.raw.return','.action_CE.zero.return','.context_CE.raw.return','.context_CE.zero.return')):
            self.raw_ce_returns+=1
        if label=='h2.complete_hard_output':
            self.hard_bundles+=1;self.hard_payloads+=len(value['emitted']['payloads'])
        return {'durable':True,'sequence':sequence,'sha256':entry['sha256'],
            'run_identity':self.run_identity,'phase_id':self.phase}
    def retain(self,envelope):return self.snapshot(envelope['label'],envelope['value'])
    def native(self,value):
        receipt=self.snapshot('native_original',value)
        op=value.get('operation');self.native_operations[op]=self.native_operations.get(op,0)+1
        if op=='native_numeric':
            if value['phase'] not in ('request','returned'):raise ValueError('Original native phase')
            table=self.native_commands if value['phase']=='request' else self.native_returns
            if value['command'] not in table:raise ValueError('Original native command')
            table[value['command']]+=1
            wire=bytes.fromhex(value['raw_hex'])
            if not wire.endswith(b'\n') or len(wire)>2048:raise ValueError('Original LF native frame')
            if value['phase']=='returned':
                if io.sha(wire)!=value['return_sha256']:raise ValueError('Native full return SHA')
                self.native_wire_bytes_returned+=len(wire)
            elif io.sha(wire[:-1])!=value['request_sha256']:raise ValueError('Native request excluding LF SHA')
        if op=='native_worker_start':self.native_start_phases.append(value['phase'])
        if op=='native_worker_terminal':
            if self.native_terminal is not None:raise ValueError('One native terminal')
            self.native_terminal=value
        return receipt
    def counts(self):
        recorder={}
        for e in self.entries:
            if e['label'].endswith((':request',':return')):
                recorder.setdefault(e['phase'],{'request':0,'return':0})[e['label'].rsplit(':',1)[1]]+=1
        return {'logical_captures':len(self.entries),'recorder_by_phase':recorder,
            'terminal_provider_returns':self.provider_returns,'raw_CE_returns':self.raw_ce_returns,
            'hard_bundles':self.hard_bundles,'hard_payloads':self.hard_payloads,
            'native_commands':dict(self.native_commands),'native_returns':dict(self.native_returns),
            'native_operations':dict(self.native_operations),'native_terminal':self.native_terminal,
            'native_start_phases':tuple(self.native_start_phases),'native_wire_bytes_returned':self.native_wire_bytes_returned,
            'raw_unique_bytes':self.raw_bytes,'disk_bytes_before_index':self.disk_bytes,'files_before_index':self.file_count}
    def finish(self):
        if self.closed:raise RuntimeError('Retention close exactly once, including failures')
        self.closed=True
        result={'schema':'ndu.H2.complete-retention.v3','run_identity':self.run_identity,
            'entries':self.entries,'blobs':self.blobs,'comparisons':self.comparisons,'counts':self.counts(),
            'old_registered_types_and_all_words':True,'new_native_private_handles_serialized':False}
        p=self._write('INDEX.json',io.json_bytes(result),closing=True)
        return {'index':{'name':'INDEX.json',**p},'counts':result['counts']}

def successful_counts(c):
    expected={'inputs':65,'checkpoint':61}
    for case in Q.CASES:
        for row in (0,1):expected[case+'_row%d'%row]=2611 if case=='center' else 1662
    commands={'HELLO':1,'LINEARIZE':360,'VJP':72,'QUIT':1}
    operations={k:v for k,v in c['native_operations'].items() if k!='native_stderr'}
    terminal=c['native_terminal'] or {}
    return {'exact_recorder_matrix':c['recorder_by_phase']=={k:{'request':v,'return':v} for k,v in expected.items()},
        'fresh_native_matrix':c['native_commands']==c['native_returns']==commands,
        'native_callbacks_excluding_stderr':operations=={'native_worker_start':2,'native_numeric':868,
            'native_c0_scalar':720,'native_c0_reverse':144,'native_worker_terminal':1},
        'native_successful_terminal':terminal.get('exit_code')==0 and terminal.get('failed') is False and
            terminal.get('terminated_on_failure') is False and terminal.get('commands')==434 and
            terminal.get('contexts')==360 and terminal.get('stdout_tail_hex')=='' and
            terminal.get('stdout_bytes')==c['native_wire_bytes_returned'] and
            list(c['native_start_phases'])==['request','returned'],
        'complete_terminal_provider':c['terminal_provider_returns']==730,
        'all_normalized_CE_two_returns':c['raw_CE_returns']==192,
        'all_center_hard_outputs':c['hard_bundles']==146 and c['hard_payloads']==584}
