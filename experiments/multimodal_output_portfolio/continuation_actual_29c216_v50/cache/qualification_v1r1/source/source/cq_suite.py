"""Fixed saved-byte semantic controls and observational CPU/I/O comparison."""
from pathlib import Path
import os
import sys
import time
import traceback
from mm4_typed import GraphView as OriginalView
from rb_graph import GraphView as CachedView
from rb_store import feed, file_token
from rb_cache import ByteMemo, DenseMemo, RAW_BYTES, REPORT_BYTES, DENSE_BYTES, DENSE_ITEMS
import gain_dense
from rb_dense import expand_inert
from cq_saved import SavedOriginal, SavedCache, ReadAudit, ReadCallTimer, sample, delta, original_with_audit, clone
import cq_io as io
import cq_words as words
import cq_contract as C

class Suite:
    def __init__(self,out,corpus,index,budget):
        self.out,self.corpus,self.index,self.budget=out,corpus,index,budget
        self.audit=ReadAudit();self.calls=0;self.checks=[]
        self.returns=[];self.baseline_token=None;self.deadline=budget.work_deadline
    def keep(self,name,value):
        return io.write(self.out/name,io.encoded(value),C.FILE_CAP,self.budget.work_check)
    def check(self,name,condition,details=None):
        self.budget.work_check()
        record={'check':name,'passed':bool(condition),'details':details}
        self.checks.append(record);self.keep('checks/%04d.json'%len(self.checks),record)
        if not condition:raise ValueError('Qualification check: '+name)
    def call(self,label,store,*,original=False):
        self.calls+=1
        if self.calls>C.READBACK_CALLS:raise ValueError('Fixed readback-call count')
        seq=self.calls
        self.keep('calls/%02d.REQUEST.json'%seq,{'label':label,'kind':'original' if original else 'cached',
            'corpus_manifest_index':io.pin(io.encoded(self.index)),
            'actual_view_registry':{'run_identity':store.run_identity,'entries':store.entries,
                'blobs':store.blobs,'dense_tuples':store.dense_tuples,'stencils':store.stencils},
            'model_or_modal_codec_calls':0})
        self.audit.begin(store.root,store.__dict__)
        before=sample();error=None;returned=None;phases=None;primary=None
        read_timer=ReadCallTimer();read_timer.start()
        try:
            if original:returned,phases=original_with_audit(store,self.budget.work_check)
            else:returned=store.readback_all()
        except BaseException as exc:
            primary=exc
            error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
            raise
        finally:
            observer_errors=[];read_timing=None;after=None
            try:read_timing=read_timer.stop()
            except BaseException as secondary:observer_errors.append({'phase':'read_timer_stop','error':repr(secondary)})
            try:after=sample()
            except BaseException as secondary:observer_errors.append({'phase':'process_sample','error':repr(secondary)})
            opened=self.audit.end()
            record={'label':label,'error':error,'timing':None if after is None else delta(before,after),'phase_timing':phases,
                    'observer_errors':observer_errors,
                    'file_read_observation':opened,'read_call_timing':read_timing,'returned':returned is not None}
            if hasattr(store,'cache_diagnostics'):record['cache']=store.cache_diagnostics()
            try:self.keep('calls/%02d.OBSERVATION.json'%seq,record)
            except BaseException as secondary:
                if primary is not None:
                    primary.add_note('Call observation preservation also failed: '+repr(secondary))
                    # An expected data rejection cannot ACK a missing observation.
                    raise RuntimeError('Complete readback observation preservation unavailable: '+repr(secondary)) from primary
                raise
            self.returns.append(record)
            if observer_errors:
                if primary is not None:
                    primary.add_note('Observation failure after primary error: '+repr(observer_errors))
                    # Fault controls catch ValueError/TimeoutError only. Keep the
                    # original error as cause, but fail the observer independently.
                    raise RuntimeError('Complete readback observations unavailable: '+repr(observer_errors)) from primary
                raise RuntimeError('Complete readback observations unavailable: '+repr(observer_errors))
        if returned is not None:
            raw=words.token(returned,self.budget.work_check)
            io.write(self.out/('calls/%02d.REPORT.typed_tokens'%seq),raw,C.INDEX_CAP,self.budget.work_check)
            self.check(label+'.all_CAS_entries_opened_and_original_EOF_paths_passed',
                       opened['all_CAS_and_entry_files_opened'])
            return returned,raw,record
    def performance(self):
        rows=[];cache=None;reference=None
        for ordinal,mode in enumerate(C.PERFORMANCE_ORDER):
            self.budget.work_check()
            if mode=='original':store=SavedOriginal(self.corpus,self.index,self.deadline)
            elif mode=='cold':
                if cache is not None:cache._clear_memos()
                cache=SavedCache(self.corpus,self.index,self.deadline);store=cache
            else:store=cache
            before_counts=dict(store._audit_counts) if mode!='original' else None
            returned,raw,observed=self.call('performance.%d.%s'%(ordinal,mode),store,original=mode=='original')
            if reference is None:reference=returned;self.baseline_token=raw
            comparison=words.compare(reference,returned,self.budget.work_check)
            self.check('performance.%d.exact_type_order_alias_and_report_bytes'%ordinal,
                       raw==self.baseline_token,comparison)
            if mode!='original':
                after=store._audit_counts
                self.check('performance.%d.every_CAS_and_entry_really_read'%ordinal,
                    after['compressed_files_fully_read']-before_counts['compressed_files_fully_read']==len(self.index['blobs'])
                    and after['logical_entries_fully_read']-before_counts['logical_entries_fully_read']==len(self.index['entries'])
                    and after['raw_bytes_fully_verified']-before_counts['raw_bytes_fully_verified']==self.index['unique_raw_bytes'])
                if mode=='warm':
                    self.check('performance.%d.actual_graph_cache_hits'%ordinal,
                        after['graph_closures_reused']-before_counts['graph_closures_reused']>=len(self.index['entries']))
                self.cache_bounds(store,'performance.%d'%ordinal)
            rows.append({'ordinal':ordinal,'mode':mode,'report':io.pin(raw),'timing':observed['timing'],
                         'phase_timing':observed['phase_timing'],'read_call_timing':observed['read_call_timing'],
                         'faster_is_not_a_pass_condition':True})
        if cache is not None:cache._clear_memos()
        return {'fixed_order':list(C.PERFORMANCE_ORDER),'observations':rows,
                'sample_count_per_mode':2,'OS_page_cache_not_reset':True,
                'no_speedup_or_population_inference':True}
    def cache_bounds(self,store,label):
        d=store.cache_diagnostics()
        for name,cap in [('raw',RAW_BYTES),('reports',REPORT_BYTES),('dense',DENSE_BYTES)]:
            x=d[name]
            self.check(label+'.'+name+'.finite_accounting',
                0<=x['charged_bytes']<=cap and 0<=x['high_water_bytes']<=cap
                and x['items']<=x['item_cap'])
        return d
    def semantics(self):
        old=SavedOriginal(self.corpus,self.index,self.deadline)
        new=SavedCache(self.corpus,self.index,self.deadline)
        registry=new._registry_identity();tokens=new._audit_all_blobs()
        new._rb_active=True;new._rb_ready=True
        reports=[];byte_probe=None;word_hits=0
        try:
            for entry in self.index['entries']:
                path=self.corpus/'entries'/entry['name'];before=file_token(path)
                raw=io.read(path,C.INDEX_CAP,entry,self.budget.work_check)
                if file_token(path)!=before:raise ValueError('Semantic entry changed')
                feed(tokens,'entry',[entry['name'],before])
                record=io.parse(raw);graph=dict(record['graph']);graph['parts']=tuple(graph['parts'])
                a=OriginalView(graph,old.load_part);b=CachedView(graph,new.load_part)
                try:
                    av=a.validate();bv=b.validate();words.compare(av,bv,self.budget.work_check)
                    original=a.materialize();cached=b.materialize()
                    raw_comparison=words.compare(original,cached,self.budget.work_check)
                    expanded,ar=gain_dense.expand_inert(original,old.dense_tuples,old.raw,record['dense_instances'])
                    restored,br=expand_inert(cached,new.dense_tuples,new._dense_instance,record['dense_instances'])
                    full=words.compare(expanded,restored,self.budget.work_check)
                    words.compare(ar,br,self.budget.work_check);word_hits+=b.word_proofs_reused
                    local_probe=None
                    if any(fragment['array_count'] or fragment['byte_value_count'] for fragment in graph['parts']):
                        probe=CachedView(graph,new.load_part)
                        try:
                            for node in range(probe.n):
                                self.budget.work_check();row=probe.node(node)
                                if row['kind'] not in ('array','bytes'):continue
                                expected=a._pool_value(row,row['kind']=='array')
                                first=probe._pool_value(row,row['kind']=='array')
                                second=probe._pool_value(row,row['kind']=='array')
                                proof=words.compare(expected,first,self.budget.work_check)
                                words.compare(expected,second,self.budget.work_check)
                                self.check('entry.%s.immediate_saved_pool_word_hit'%entry['name'],
                                    probe.word_proofs_reused==1 and first is second)
                                word_hits+=probe.word_proofs_reused
                                local_probe={'node':node,'row':row,'comparison':proof,
                                             'word_proofs_computed':probe.word_proofs_computed,
                                             'word_proofs_reused':probe.word_proofs_reused}
                                break
                            if local_probe is None:raise ValueError('Declared pool has an original graph node')
                        finally:probe.close()
                    reports.append({'entry':entry,'skeleton':raw_comparison,'expanded':full,
                                    'view_word_proofs_reused':b.word_proofs_reused,
                                    'immediate_first_original_pool_probe':local_probe})
                finally:a.close();b.close()
                if byte_probe is None:
                    for fragment in graph['parts']:
                        pa=new.load_part(fragment['capture']);pb=new.load_part(fragment['capture'])
                        for position,(ba,bb) in enumerate(zip(pa['byte_values'],pb['byte_values'],strict=True)):
                            if len(ba)>1:
                                oa=old.load_part(fragment['capture'])['byte_values'][position]
                                ob=old.load_part(fragment['capture'])['byte_values'][position]
                                self.check('bytes.same_original_words_fresh_occurrences',
                                    ba==bb==oa==ob and ba is not bb and oa is not ob)
                                proof=words.compare((oa,oa,ob),(ba,ba,bb),self.budget.work_check)
                                byte_probe={'part':fragment['capture'],'slot':position,'source_words':io.pin(ba),
                                            'derived_control_not_new_scientific_capture':True,'comparison':proof}
                                break
                        if byte_probe is not None:break
            dense_probe=None
            if new.dense_tuples:
                key=sorted(new.dense_tuples)[0];item=new.dense_tuples[key]
                a=gain_dense.load_item(key,item,old.raw);b=gain_dense.load_item(key,item,old.raw)
                x=new._dense_instance(key,item);y=new._dense_instance(key,item)
                self.check('dense.distinct_occurrences_and_repeated_ref',a is not b and x is not y and len(a)>0)
                dense_probe={'key':key,'comparison':words.compare((a,a,b),(x,x,y),self.budget.work_check),
                             'derived_control_not_new_scientific_capture':True}
            self.check('semantic_session.full_registry_and_file_tokens',
                registry==new._registry_identity() and tokens.digest()==new._final_file_tokens())
            if any(x in self.index['categories'] for x in ('bytes','array')):
                self.check('actual_view_word_cache_hit',word_hits>0)
            return {'complete':byte_probe is not None and dense_probe is not None,
                    'graphs':reports,'bytes_alias':byte_probe,'dense_alias':dense_probe,
                    'additional_full_CAS_audit_sessions':1,'whole_materialized_graphs_cached':0}
        finally:
            new._rb_active=new._rb_ready=False;new._clear_memos()
    def caps(self):
        first=next(iter(self.index['blobs'].values()))
        raw=SavedOriginal(self.corpus,self.index,self.deadline).raw(first)
        value=(raw or b'\0')[:64]
        bounded=ByteMemo(4096,2);lru=ByteMemo(1024,8,lru=True)
        for k in range(4):
            key=('derived-control-%02d'%k).encode()
            bounded.put(key,value);lru.put(key,value)
        lru.put(b'oversize',value*2048)
        self.check('byte_cache_control_caps',
            len(bounded.values)==2 and bounded.skipped==2 and bounded.charged<=4096
            and len(lru.values)<=8 and lru.charged<=1024 and lru.skipped>=1)
        dense_result=None
        if self.index['dense_tuples']:
            key=sorted(self.index['dense_tuples'])[0]
            old=SavedOriginal(self.corpus,self.index,self.deadline)
            actual=gain_dense.load_item(key,self.index['dense_tuples'][key],old.raw)
            d=DenseMemo();d.put(key.encode(),actual)
            count=DENSE_BYTES//max(1,sys.getsizeof(actual[0]))+1
            oversized=(actual[0],)*count
            d.put(b'derived-oversize-control',oversized)
            self.check('dense_cache_actual_caps_and_decline',
                d.charged<=DENSE_BYTES and d.high_water<=DENSE_BYTES
                and len(d.values)<=DENSE_ITEMS and d.skipped>=1)
            dense_result={**d.record(),'derived_repeated_saved_scalar_count':count,
                          'item_ceiling_not_stress_filled':True}
            del oversized;d.clear()
        return {'byte_controls':{'configured_production_caps_unchanged':True,
                    'small_constructor_test_caps':(4096,2,1024,8),
                    'bounded':bounded.record(),'lru':lru.record()},'dense':dense_result}
    def mutate(self,path,body):
        # Deliberate faults are confined to fresh private corpus copies.
        p=Path(path)
        if self.out/'faults' not in p.parents:raise ValueError('No mutation outside qualification scratch')
        before=io.read(p,C.FILE_CAP,guard=self.budget.work_check);st=os.stat(p,follow_symlinks=False)
        fd=os.open(p,os.O_WRONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:
            view=memoryview(body);os.ftruncate(fd,0)
            while view:
                self.budget.work_check();n=os.write(fd,view)
                if n<=0:raise OSError('Fault write incomplete')
                view=view[n:]
            os.fsync(fd)
        finally:os.close(fd)
        os.utime(p,ns=(st.st_atime_ns,st.st_mtime_ns+1000000),follow_symlinks=False)
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
        try:os.fsync(fd)
        finally:os.close(fd)
        io.sync(p.parent)
        actual=io.read(p,C.FILE_CAP,guard=self.budget.work_check)
        if actual!=body:raise ValueError('Complete deliberate mutant retention')
        return {'before':io.pin(before),'after':io.pin(actual),'original_corpus_modified':False}
    def faults(self):
        result=[]
        for kind in C.FAULT_ORDER:
            target=self.out/'faults'/kind/'corpus'
            index=clone(self.corpus,target,self.index,self.budget.work_check)
            owner=self
            class Midpass(SavedCache):
                armed=False
                mutation=None
                def _audit_all_blobs(self):
                    digest=super()._audit_all_blobs()
                    if self.armed:
                        self.armed=False
                        h=sorted(self.blobs)[0];p=self.root/'blobs'/(h+'.zlib')
                        b=io.read(p,C.FILE_CAP,guard=owner.budget.work_check)
                        self.mutation=owner.mutate(p,b[:-1]+bytes([b[-1]^1]))
                    return digest
            store=Midpass(target,index,self.deadline) if kind=='midpass_change' else SavedCache(target,index,self.deadline)
            _,warm,_=self.call('fault.%s.warm'%kind,store)
            self.check('fault.%s.warm_original_output'%kind,warm==self.baseline_token)
            prefix={'kind':kind,'warmed_report':io.pin(warm),'real_prior_completed_readback':True}
            self.keep('faults/'+kind+'/DURABLE_PREFIX.json',prefix)
            mutation=None
            if kind in ('compressed_flip','zlib_eof'):
                h=sorted(index['blobs'])[0];p=target/'blobs'/(h+'.zlib')
                b=io.read(p,C.FILE_CAP,guard=self.budget.work_check)
                changed=b[:-1]+bytes([b[-1]^1]) if kind=='compressed_flip' else b[:-1]
                mutation=self.mutate(p,changed)
                if kind=='zlib_eof':index['blobs'][h]['compressed']=io.pin(changed)
            elif kind=='entry_flip':
                e=index['entries'][0];p=target/'entries'/e['name']
                b=io.read(p,C.INDEX_CAP,guard=self.budget.work_check)
                mutation=self.mutate(p,b[:-1]+bytes([b[-1]^1]))
            elif kind=='midpass_change':store.armed=True
            else:store.deadline=time.monotonic()-1
            self.keep('faults/'+kind+'/MUTANT_INDEX.json',index)
            error=None
            try:self.call('fault.%s.reject'%kind,store)
            except (ValueError,TimeoutError) as exc:error={'type':type(exc).__name__,'message':str(exc)}
            if kind=='compressed_flip':expected=error is not None and error['message']=='Original full byte identity differs'
            elif kind=='zlib_eof':expected=error is not None and error['message']=='Complete bounded compressed member EOF and original SHA'
            elif kind=='entry_flip':expected=error is not None and error['message'].startswith('Full original identity mismatch:')
            elif kind=='midpass_change':expected=error is not None and error['message']=='Complete immutable catalog and entry prefix changed during readback'
            else:expected=error is not None and error['type']=='TimeoutError' and error['message']=='Absolute raw-gain retention deadline'
            self.check('fault.%s.exact_expected_rejection'%kind,expected,error)
            self.check('fault.%s.failed_and_all_memos_invalidated'%kind,
                store.failed and not store._rb_active and not store._rb_ready
                and not store._raw_memo.values and not store._report_memo.values and not store._dense_memo.values)
            if kind=='midpass_change':mutation=store.mutation
            retained=io.read(self.out/'faults'/kind/'DURABLE_PREFIX.json',65536,guard=self.budget.work_check)
            self.check('fault.%s.prior_durable_prefix_unchanged'%kind,retained==io.encoded(prefix))
            result.append({'kind':kind,'error':error,'mutation':mutation,'prior_prefix':io.pin(retained),
                           'expected_failure_not_producer_failure_relabel':True})
        return result
    def run(self):
        performance=self.performance()
        semantic=self.semantics();caps=self.caps();faults=self.faults()
        self.check('fixed_complete_readback_invocation_count',self.calls==C.READBACK_CALLS,{'calls':self.calls})
        complete=semantic['complete'] and not self.index['missing_categories']
        return {'schema':'ndu.full94.cache-qualification-result.v1','passed':complete,
                'status':'QUALIFIED_FIXED_SAVED_CORPUS' if complete else 'PARTIAL_INPUT_COVERAGE',
                'performance':performance,'semantics':semantic,'caps':caps,'faults':faults,
                'checks':self.checks,'readback_calls':self.calls,
                'new_scientific_calls':dict(C.NO_SCIENCE),'lossless_retention_word_pack_unpack_performed':True,
                'whole_FULL94_performance_or_completion_claimed':False}
