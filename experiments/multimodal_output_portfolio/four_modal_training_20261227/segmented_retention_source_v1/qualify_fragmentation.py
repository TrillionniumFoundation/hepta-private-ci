"""Eight fixed synthetic storage/gate cases. Source-only until authorized.

No numerical owner constructors, model/native/LP/codec/target calls are used.
The27 synthetic dataclasses test storage fields, not scientific owner validity.
The positive192 case tests a storage boundary, not a1491-call endpoint.
"""
import argparse,hashlib,importlib.abc,json,os,resource,struct,sys,time,traceback
from dataclasses import make_dataclass
from fractions import Fraction
from pathlib import Path

CASE_IDS=('Q01_registry_words_aliases','Q02_large_logical_graph',
          'Q03_missing_reordered_tampered_parts','Q04_tail_and_marker',
          'Q05_partial_logical_no_ACK','Q06_target_before_seal',
          'Q07_only191_payloads','Q08_all192_before_callback')
PLAN={'schema':'ndu.modal4.fragmentation-pure8.plan.v1','cases':CASE_IDS,
      'science_seconds':180,'child_wait_seconds':240,'normal_seconds':300,
      'cpu_soft_hard':(180,200),'address_space_bytes':2<<30,
      'fixture_store_cap':256<<20,'all_output_bytes_cap':512<<20,
      'source_numerical_imports':0,'original_target_reads':0,
      'model_native_LP_codec_calls':0,'large_logical_nodes':250003,
      'old_per_frame_node_cap':250000,'expected_checks':40}


class NoNumericalImports(importlib.abc.MetaPathFinder):
    def __init__(self,names):self.names=set(names)|{'torch','scipy','native_c0_client'}
    def find_spec(self,fullname,path=None,target=None):
        if fullname.split('.')[0] in self.names:
            raise ImportError('Pure storage qualification forbids numerical module: '+fullname)
        return None


class Suite:
    def __init__(self,root,source_sha):
        self.root=Path(root);self.root.mkdir(parents=False,exist_ok=False)
        self.source_sha=source_sha;self.start=time.monotonic();self.rows=[];self.checks=[]
        self.originals=[];self.sequence=0;self.current=None;self.known={};self.classes={}
        for name,members in typed.CLASS_FIELDS.items():
            module,short=name.rsplit('.',1)
            cls=make_dataclass(short,[(field,object) for field in members],frozen=True)
            cls.__module__=module;self.classes[name]=cls
        self.note('plan',PLAN)

    def guard(self):
        if time.monotonic()-self.start>=PLAN['science_seconds']:
            raise TimeoutError('Fixed pure8 before-next-operation wall boundary')
        size=sum(p.stat().st_size for p in self.root.rglob('*') if p.is_file())
        if size>PLAN['all_output_bytes_cap']:raise ValueError('Fixed pure8 retained-byte bound')

    def note(self,tag,value):
        # No deadline check before an already-returned observation is retained.
        self.sequence+=1;name='originals/%04d_%s.json'%(self.sequence,tag)
        pin=save(self.root/name,value);self.originals.append({'name':name,**pin});return pin

    def check(self,name,passed):
        row={'case':self.current,'name':name,'passed':bool(passed)}
        self.note('check',row);self.checks.append(row)
        if not row['passed']:raise AssertionError(name)

    def rejected(self,tag,fn):
        try:result=fn()
        except BaseException as error:
            row={'tag':tag,'returned':False,'error':{'type':type(error).__name__,'message':str(error)}}
            self.note('rejection_return',row)
            if isinstance(error,TimeoutError) or not isinstance(error,(ValueError,TypeError,OSError,RuntimeError)):raise
            return row
        else:
            self.note('unexpected_return',{'tag':tag,'returned':True,'value':result})
            raise AssertionError('Expected rejection did not occur: '+tag)

    def admission(self,kind):
        value={'source_manifest_sha256':self.source_sha,'declared_work':cost(),
               'pure_synthetic':True,'actual_observations_or_owners':False}
        if kind!='training':
            value.update(cohort_identity='1'*64,observation_identities=('2'*64,'3'*64),
                base_identity='4'*64,actuator_identity='5'*64,
                actuator_source_manifest_sha256=self.source_sha,kernel_identity='6'*64,
                critic_identity='7'*64)
        return value

    def phase(self,name,kind='training',phase_id=None):
        self.guard();seconds=max(1.,PLAN['science_seconds']-(time.monotonic()-self.start))
        p=PhaseRetention(self.root/name,phase_id=phase_id or name,kind=kind,
            seconds=seconds,raw_cap=PLAN['fixture_store_cap'],source_manifest_sha256=self.source_sha,
            admission=self.admission(kind),classes=self.classes)
        return p,Recorder(cost(),p.retain,max_calls=4096)

    def partial_close(self,phase,recorder):
        # A synthetic boundary is not a complete scientific phase. Never create
        # a PHASE_REFERENCE or claim1491 calls just to finish a storage fixture.
        try:
            close=phase.store.close();self.note('partial_store_close',close)
        finally:phase.closed=True
        save(phase.root/'PURE_PARTIAL_BOUNDARY.json',{
            'qualification_only':True,'full_endpoint_executed':False,'full_phase_reference_issued':False,
            'logical_entries':phase.entries,'actual_recorder':recorder.record(),
            'actual_store_close':phase.store.close_report})
        return close

    def close_failed(self,phase,recorder,expected=1):
        self.rejected('failed_phase_close',lambda:phase.close(recorder,expected_named=expected))

    def run_case(self,name,fn):
        self.guard();self.current=name;before=len(self.checks);started=time.monotonic()
        self.note('case_intent',{'case':name})
        try:
            value=fn(self);self.note('case_return',{'case':name,'value':value})
            row={'case':name,'passed':True,'checks':len(self.checks)-before,
                 'wall_seconds':time.monotonic()-started,'return':value}
            self.rows.append(row);self.note('case_terminal',row)
        except BaseException as error:
            row={'case':name,'passed':False,'checks':len(self.checks)-before,
                 'wall_seconds':time.monotonic()-started,
                 'error':{'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}}
            self.rows.append(row);self.note('case_terminal',row);raise
        finally:self.current=None


def return_entry(phase):
    rows=[e for e in phase.entries if e['role']=='return']
    if len(rows)!=1:raise ValueError('One synthetic actual return')
    return rows[0]


def view_return(phase,entry,original,suite):
    session=Session(phase.store.root);view=None
    try:
        view=session.view(entry)
        validation=view.validate();suite.note('typed_validation_return',validation)
        comparison=view.compare_original(original,suite.classes);suite.note('original_comparison_return',comparison)
        return validation,comparison
    finally:
        if view is not None:view.close()
        session.close()


def q01(s):
    phase,rec=s.phase('q01');reference=None
    a=np.frombuffer(struct.pack('<dddd',0.,-0.,1.,-1.),dtype='<f8');b=a.copy()
    f=np.asfortranarray(np.asarray([[0.,-0.],[3.,-4.]],dtype='<f8'))
    shared=(a,Fraction(1,1<<1074),b'original\x00\xff')
    instances=tuple(cls(*[shared for _ in typed.CLASS_FIELDS[name]]) for name,cls in s.classes.items())
    value={'registry':instances,'arrays':(a,a,b,f),'scalar_words':(0.,-0.,np.float32(-0.)),
           'fractions':(Fraction(1,1<<1074),Fraction(-3,7)),'alias':shared}
    try:
        returned=rec.call('pure.registry_return',cost(),lambda:value)
        reference=phase.close(rec,expected_named=1);s.note('phase_close_return',reference)
        entry=return_entry(phase);validation,comparison=view_return(phase,entry,returned,s)
        session=Session(phase.store.root);view=session.view(entry)
        try:
            live,live_report=view.restore_live(s.classes);s.note('registered_restore_return',live_report)
            decoded=view.materialize();s.note('small_projection_description',{
                'class_names':[v[typed.INERT] for v in decoded['registry']],
                'array_dtype_shapes':[(x.dtype.str,list(x.shape)) for x in decoded['arrays']],
                'float_word_hex':[struct.pack('<d',x).hex() for x in decoded['scalar_words'][:2]],
                'fraction_words':[[str(x.numerator),str(x.denominator)] for x in decoded['fractions']]})
        finally:view.close();session.close()
        s.check('all27 exact synthetic registry classes',len(instances)==27 and set(validation['class_counts'])==set(typed.CLASS_FIELDS))
        s.check('one complete object of each exact field list',all(n==1 for n in validation['class_counts'].values()))
        s.check('full original ordered words and registered restore compare',comparison['passed'] and comparison['full_original_words'] and live_report['passed'] and all(type(x) is cls for x,cls in zip(live['registry'],s.classes.values())))
        s.check('signed zero F64 preserved',struct.pack('<d',decoded['scalar_words'][1])==struct.pack('<d',-0.))
        s.check('Fortran array shape order words immutable',decoded['arrays'][3].flags.f_contiguous and not decoded['arrays'][3].flags.writeable and typed.word_bytes(decoded['arrays'][3])==typed.word_bytes(f))
        s.check('repeated array aliases preserved',decoded['arrays'][0] is decoded['arrays'][1])
        s.check('distinct identical arrays remain distinct views',decoded['arrays'][0] is not decoded['arrays'][2] and typed.word_bytes(decoded['arrays'][0])==typed.word_bytes(decoded['arrays'][2]))
        s.check('1075bit denominator and numpy signed zero retained',decoded['fractions'][0]==Fraction(1,1<<1074) and decoded['scalar_words'][2].tobytes()==np.float32(-0.).tobytes())
        err=s.rejected('closed_phase',lambda:phase.retain({'label':'pure.after_close','value':0}))
        s.check('closed phase refuses without another logical entry',err['error']['type']=='ValueError' and len(phase.entries)==reference['counts']['logical_returns'])
        s.check('recorded durable callback counts agree',reference['counts']['named_calls']==1 and reference['counts']['logical_returns']==4)
        s.known['q01']={'root':str(phase.store.root),'entry':entry,'reference':reference}
        return {'registry_classes':27,'validation':validation,'comparison':comparison,'reference':reference}
    finally:
        if not phase.store.close_attempted:s.partial_close(phase,rec)


def q02(s):
    phase,rec=s.phase('q02');graph=tuple((i,(i+1,-0.)) for i in range(125001))
    try:
        value=rec.call('pure.large_return',cost(),lambda:graph)
        ref=phase.close(rec,expected_named=1);s.note('phase_close_return',ref)
        entry=return_entry(phase);validation,comparison=view_return(phase,entry,value,s)
        s.check('250003 actual compound nodes exceed old250000',validation['nodes']==PLAN['large_logical_nodes'] and validation['nodes']>MAX_RECORDS)
        s.check('one logical return spans multiple complete parts',len(entry['parts'])>1)
        s.check('old physical250000 cap unchanged',MAX_RECORDS==250000)
        session=Session(phase.store.root);view=session.view(entry)
        try:
            restored,restored_report=view.restore_live(s.classes);s.note('large_registered_restore_return',restored_report)
            restored_ok=(restored_report['passed'] and restored_report['nodes']==250003 and len(restored)==125001)
        finally:restored=None;view.close();session.close()
        s.check('whole large graph exact compare and full registered restore',comparison['passed'] and comparison['nodes']==250003 and restored_ok)
        s.check('full named return remains one and fully ACKed',ref['counts']['named_calls']==1 and entry['ack_returned'] and entry['data_durable'])
        s.known['q02']={'root':str(phase.store.root),'entry':entry,'reference':ref}
        return {'validation':validation,'comparison':comparison,'reference':ref}
    finally:
        graph=None
        if not phase.store.close_attempted:s.partial_close(phase,rec)


def q03(s):
    known=s.known['q02'];session=Session(known['root'])
    try:
        graph=session.load(known['entry']['capture'])['graph']
        def attempt(m,loader=None):
            view=typed.GraphView(m,loader or session.load)
            try:return view.validate()
            finally:view.close()
        missing=dict(graph,parts=graph['parts'][1:])
        r=s.rejected('missing_original_part',lambda:attempt(missing))
        s.check('missing fragment rejects',r['error']['type']=='ValueError')
        reordered=dict(graph,parts=tuple(reversed(graph['parts'])))
        r=s.rejected('reordered_original_parts',lambda:attempt(reordered))
        s.check('reordered fragments reject',r['error']['type']=='ValueError')
        other=dict(graph,logical_id=graph['logical_id']+1)
        r=s.rejected('different_logical_identity',lambda:attempt(other))
        s.check('cross logical fragment rejects',r['error']['type']=='ValueError')
        def corrupted(pin):
            value=session.load(pin)
            if value['nodes_jsonl']:
                raw=value['nodes_jsonl'];return dict(value,nodes_jsonl=bytes([raw[0]^1])+raw[1:])
            return value
        r=s.rejected('actual_node_bytes_tampered',lambda:attempt(graph,corrupted))
        s.check('full raw node SHA rejects bit tamper',r['error']['type']=='ValueError')
        return {'four_rejections':True,'original_store_unchanged':True}
    finally:session.close()


def copy_file(source,target):
    target.parent.mkdir(parents=True,exist_ok=True)
    with Path(source).open('rb') as src,target.open('xb') as dst:
        while block:=src.read(1<<20):dst.write(block)
        dst.flush();os.fsync(dst.fileno())


def q04(s):
    source=Path(s.known['q01']['root']);observed=[]
    for kind in ('eof','tamper','no_marker'):
        target=s.root/('q04_'+kind);target.mkdir()
        copy_file(source/FILE,target/FILE)
        if kind!='no_marker':copy_file(source/'GROUP_CLOSE.json',target/'GROUP_CLOSE.json')
        with (target/FILE).open('r+b') as f:
            if kind=='eof':f.truncate(f.seek(0,2)-1)
            elif kind=='tamper':
                f.seek(40);b=f.read(1);f.seek(40);f.write(bytes([b[0]^1]))
            f.flush();os.fsync(f.fileno())
        s.note('corrupt_copy_identity',{'kind':kind,'journal':record(target/FILE,256<<20)})
        def attempt():
            ses=Session(target)
            try:return {'accepted':True,'frames':ses.index['frame_count']}
            finally:ses.close()
        value=s.rejected('closed_copy_'+kind,attempt);observed.append(value)
        s.check(kind+' cannot be read as durable success',value['returned'] is False)
    return {'returned_errors':observed,'only_owned_copies_modified':True}


def q05(s):
    phase,rec=s.phase('q05');capture=phase.store.capture;hit={'faults':0,'operator':0}
    def fault(name,value,**kwargs):
        if name=='logical_000003_complete' and hit['faults']==0:
            hit['faults']+=1;raise OSError('Fixed synthetic loss after durable part, before logical manifest')
        returned=capture(name,value,**kwargs)
        if name.startswith('logical_000003_part_'):phase.store.flush('synthetic_before_logical_fault')
        return returned
    phase.store.capture=fault
    def body():hit['operator']+=1;return np.asarray([0.,-0.,3.],dtype='<f8')
    try:
        failure=s.rejected('logical_capture_failed_after_part',lambda:rec.call('pure.partial_return',cost(),body))
        phase.store.capture=capture
        entry=next(e for e in phase.entries if e['role']=='return');ledger=rec.record()
        s.note('partial_original_state',{'failure':failure,'hit':hit,'entry':entry,'ledger':ledger,
             'part_descriptors':[phase.store.capture_descriptor(p['name']) for p in entry['parts']]})
        s.check('exactly one actual synthetic operator returned',hit=={'faults':1,'operator':1})
        s.check('returned and entered remain actual true',ledger['rows'][0]['operator_entered'] and ledger['rows'][0]['returned'])
        s.check('returned does not become return retained',ledger['rows'][0]['return_retained'] is False and ledger['failed'])
        s.check('earlier fragment really durable',len(entry['parts'])==1 and phase.store.capture_descriptor(entry['parts'][0]['name'])['durable'])
        s.check('no complete manifest or logical durable ACK',entry['capture'] is None and not entry['recorded'] and not entry['data_durable'] and not entry['ack_returned'])
        s.close_failed(phase,rec)
        s.check('no successful phase reference on failed prefix',not (phase.root/'PHASE_REFERENCE.json').exists() and (phase.root/'FINAL_PREFIX.json').is_file())
        return {'actual_ledger':ledger,'partial_entry':entry,'faults':hit,'scientific_operator_calls':0}
    finally:
        phase.store.capture=capture
        if not phase.store.close_attempted:s.partial_close(phase,rec)


def q06(s):
    phase,rec=s.phase('q06','full','baseline');entered=[]
    try:
        value=s.rejected('first_target_before_full_seal',lambda:rec.call('modal.target_release',cost(),lambda:entered.append('entered')))
        s.note('target_gate_original',{'error':value,'entered':entered,'ledger':rec.record(),'seal':phase.payload_seal})
        s.check('target function never entered',entered==[])
        s.check('request retained but no operator entered',len(rec.rows)==1 and rec.rows[0]['operator_entered'] is False)
        s.check('no seal and failed callback cannot be relabelled',phase.payload_seal is None and rec.failed and phase.failed)
        s.close_failed(phase,rec,1491)
        return {'target_function_entries':0,'actual_ledger':rec.record()}
    finally:
        if not phase.store.close_attempted:s.partial_close(phase,rec)


def synthetic_seal(s,phase,rec,*,omit_last=False):
    keys=tuple(('static',i) for i in range(16))+tuple(('paid',m,sign) for m in range(4) for sign in (-1,1))
    rows=[];total=0
    for i,observation in enumerate(phase.admission['observation_identities']):
        ids=[];receipts=[];payloads=[]
        for j,key in enumerate(keys):
            fid=hashlib.sha256(('synthetic-frame-%d-%d'%(i,j)).encode()).hexdigest()
            raw=tuple(('synthetic-%d-%d-%d'%(i,j,m)).encode() for m in range(4))
            if omit_last and i==1 and j==23:raw=raw[:3]
            returned={'frame_identity':fid,'output_identity':hashlib.sha256(fid.encode()).hexdigest(),
                'emitted':{'observation_identity':observation,'payloads':raw},
                'target_release_authorized':False,'automatic_adoption':False}
            receipt=rec.snapshot('modal.complete_hard_output_return',returned)
            ids.append((key,fid));receipts.append(receipt)
            for mode,value in enumerate(raw):
                payloads.append({'key':key,'mode':mode,'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()});total+=1
        meta={'source_manifest_sha256':phase.source_sha,'base_identity':phase.admission['base_identity'],
            'actuator_identity':phase.admission['actuator_identity'],'kernel_identity':phase.admission['kernel_identity'],
            'critic_owner_identity':phase.admission['critic_identity'],'packet_identity':observation,
            'bundles':24,'payload_count':96,'target_reads':0,'frame_identities':tuple(ids),
            'complete_return_receipts':tuple(receipts),'payloads':tuple(payloads)}
        rows.append({'metadata':meta})
    return {'schema':'ndu.modal4.cohort-generation-seal.v1','rows':tuple(rows),'cohort_identity':phase.admission['cohort_identity'],
            'bundles':48,'payloads':192,'target_reader_called':False},total


def q07(s):
    phase,rec=s.phase('q07','full','baseline');entered=[]
    try:
        seal,n=synthetic_seal(s,phase,rec,omit_last=True)
        err=s.rejected('invalid191_generation_seal',lambda:rec.snapshot('modal.complete_cohort_generation_seal',seal))
        s.rejected('failed_gate_no_target_retry',lambda:rec.call('modal.target_release',cost(),lambda:entered.append(True)))
        s.note('only191_original_outcome',{'actual_payloads':n,'error':err,'callback_entries':len(entered),
            'last_entry':phase.entries[-1],'ledger':rec.record()})
        s.check('exactly191 complete synthetic payload bytes insufficient',n==191 and phase.payload_seal is None)
        s.check('no target callback after missing payload',entered==[] and rec.rows==[])
        s.check('generation callback never gets successful ACK',phase.failed and not phase.entries[-1]['ack_returned'])
        s.close_failed(phase,rec,1491)
        return {'actual_synthetic_payloads':n,'target_function_entries':0,'ordinary_failure_preserved':True}
    finally:
        if not phase.store.close_attempted:s.partial_close(phase,rec)


def q08(s):
    phase,rec=s.phase('q08','full','baseline');entered=[]
    try:
        seal,n=synthetic_seal(s,phase,rec)
        receipt=rec.snapshot('modal.complete_cohort_generation_seal',seal)
        s.note('actual_generation_receipt',receipt)
        def synthetic_target():entered.append(True);return {'synthetic_target':True,'file_reads':0}
        returned=rec.call('modal.target_release',cost(),synthetic_target)
        s.note('synthetic_target_original_return',returned)
        proof=phase.payload_seal;pin=receipt['payload_readback']['record']
        s.check('all192 actual typed bytes verified',n==192 and proof['verified'] and proof['full_original_payloads_read']==192)
        s.check('all48 complete hard return identities checked',len(proof['returns'])==48 and proof['bundles']==48)
        s.check('dummy callback entered exactly once with no target files',entered==[True] and returned=={'synthetic_target':True,'file_reads':0})
        rq=next(e for e in phase.entries if e['role']=='request')
        s.check('target request strictly follows sealed generation',rq['sequence']>proof['seal_sequence'])
        s.check('extra payload receipt binds actual report bytes',record(phase.root/pin['name'],16<<20)=={k:pin[k] for k in ('bytes','sha256')} and receipt['payload_readback']['schema']=='ndu.modal4.payload-readback.v1')
        closed=s.partial_close(phase,rec);session=Session(phase.store.root);used=set();stats=[]
        try:
            for e in phase.entries:
                view=session.view(e)
                try:stats.append(view.validate())
                finally:view.close()
                used.add(e['capture']['name']);used.update(p['name'] for p in e['parts'])
            all_originals=used==set(session.index['captures']) and not session.index['events']
        finally:session.close()
        s.note('all_positive_boundary_typed_returns',{'actual_logical':len(stats),'validations':stats,'close':closed})
        s.check('all recorded boundary parts complete and durable',all_originals and all(e['ack_returned'] and e['data_durable'] for e in phase.entries) and closed['status']=='ACKNOWLEDGED_COMPLETE')
        return {'proof':proof,'actual_generation_receipt':receipt,'callback_entries':1,
            'synthetic_records_only':True,'full_endpoint_executed':False,'qualification_close_only':True}
    finally:
        if not phase.store.close_attempted:s.partial_close(phase,rec)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True);parser.add_argument('--source-sha',required=True)
    args=parser.parse_args();source=Path(__file__).resolve().parent
    sys.path[:0]=[str(source),str(source/'vendor')]
    global np,typed,PhaseRetention,Session,Recorder,cost,save,record,FILE,MAX_RECORDS
    import numpy as np
    import mm4_typed as typed
    sys.meta_path.insert(0,NoNumericalImports(name.rsplit('.',1)[0] for name in typed.CLASS_FIELDS))
    def audit(event,values):
        if event in ('socket.__new__','subprocess.Popen','os.system'):
            raise RuntimeError('No network/subprocess in pure synthetic child')
    sys.addaudithook(audit)
    from mm4_recording import PhaseRetention
    from mm4_readback import Session
    from modal_recording import Recorder,cost
    from actor72_io import save,record
    from n4_return_pack import FILE,MAX_RECORDS
    suite=None;failure=None;start=time.monotonic()
    try:
        suite=Suite(args.output,args.source_sha)
        save(suite.root/'ENVIRONMENT.original.json',{'python':sys.version,'numpy_version':np.__version__,
            'numpy_origin':np.__file__,'scope':'Pinned selected NumPy and interpreter, not a complete OS lock'})
        for name,fn in zip(CASE_IDS,(q01,q02,q03,q04,q05,q06,q07,q08)):suite.run_case(name,fn)
        if len(suite.rows)!=8 or len(suite.checks)!=PLAN['expected_checks'] or not all(x['passed'] for x in suite.checks):
            raise ValueError('Exactly eight complete cases and40 fixed assertions')
        forbidden=sorted(set(sys.modules)&NoNumericalImports(name.rsplit('.',1)[0] for name in typed.CLASS_FIELDS).names)
        if forbidden:raise ValueError('Numerical import occurred: '+repr(forbidden))
        suite.guard()
    except BaseException as error:failure={'type':type(error).__name__,'message':str(error),'traceback':traceback.format_exc()}
    finally:
        if suite is not None:
            result={'schema':'ndu.modal4.fragmentation-pure8.result.v1','passed':failure is None,
                'error':failure,'cases':suite.rows,'checks':suite.checks,'plan':PLAN,
                'source_manifest_sha256':args.source_sha,'original_returns':suite.originals,
                'new_model_native_LP_FD_VJP_codec_target_calls':0,
                'synthetic27_dataclasses_not_scientific_valid_owners':True,
                'old_pure10_not_reexecuted':True,'old_T_or_four_modal_science_not_reexecuted':True,
                'wall_seconds':time.monotonic()-start,'max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
            save(suite.root/'RESULT.json',result)
    if failure is not None:raise RuntimeError('Pure8 failed: '+failure['message'])
    print(json.dumps({'passed':True,'cases':8,'checks':40,'scientific_calls':0},sort_keys=True))


if __name__=='__main__':main()
