"""Read-only rehydrated views of original saved state; never Store constructors."""
from pathlib import Path
import json
import os
import resource
import sys
import time
from gh_retention import Store as OriginalStore
from hl_retention import RetainedView
from rb_store import Store as CachedStore
from rb_cache import ByteMemo, DenseMemo, RAW_BYTES, RAW_ITEMS, REPORT_BYTES, REPORT_ITEMS
import cq_io as io

def state(obj, root, index, deadline):
    obj.root=Path(root);obj.run_identity=index['run_identity'];obj.deadline=deadline
    obj.blobs=index['blobs'];obj.entries=index['entries'];obj.stencils=index['stencils']
    obj.dense_tuples=index['dense_tuples'];obj.closed=False;obj.failed=False
    obj.phase='saved_only';obj.packet_identity=None
    # Unused capture fields are explicit; no admitted_classes/live restoration.
    obj.classes={};obj.comparisons=[];obj.candidate_cache={};obj.return_counts={}
    obj.raw_bytes=sum(x['bytes'] for x in obj.blobs.values())
    obj.disk_bytes=sum(x['compressed']['bytes'] for x in obj.blobs.values())
    obj.files=len(obj.blobs)+len(obj.entries);obj.graph_id=0
    obj.node_bytes={'stencil':0,'skeleton':0};obj.node_blobs={'stencil':set(),'skeleton':set()}

class SavedOriginal(OriginalStore):
    def __init__(self,root,index,deadline):state(self,root,index,deadline)
    def _write(self,*a,**k):raise RuntimeError('No capture/write in a saved original view')
    def blob(self,*a,**k):raise RuntimeError('No new CAS in a saved original view')
    def snapshot(self,*a,**k):raise RuntimeError('No scientific capture in qualification')
    def close(self):raise RuntimeError('No rewriting a producer INDEX')

class SavedCache(CachedStore):
    def __init__(self,root,index,deadline):
        state(self,root,index,deadline)
        self._rb_active=self._rb_ready=False
        self._raw_memo=ByteMemo(RAW_BYTES,RAW_ITEMS,lru=True)
        self._report_memo=ByteMemo(REPORT_BYTES,REPORT_ITEMS)
        self._dense_memo=DenseMemo()
        self._audit_counts=dict(passes_started=0,passes_completed=0,
            compressed_files_fully_read=0,compressed_bytes_fully_read=0,
            raw_bytes_fully_verified=0,logical_entries_fully_read=0,
            graph_closures_computed=0,graph_closures_reused=0,
            view_word_proofs_computed=0,view_word_proofs_reused=0,invalidated_passes=0)
    def _write(self,*a,**k):raise RuntimeError('No capture/write in a saved cache view')
    def blob(self,*a,**k):raise RuntimeError('No new CAS in a saved cache view')
    def snapshot(self,*a,**k):raise RuntimeError('No scientific capture in qualification')
    def close(self):raise RuntimeError('No rewriting a producer INDEX')

def sample():
    u=resource.getrusage(resource.RUSAGE_SELF)
    with open('/proc/self/io','r',encoding='ascii') as f:raw=f.read(8193)
    if len(raw)>8192:raise ValueError('Bounded actual process I/O counters')
    values={}
    for line in raw.splitlines():
        name,value=line.split(':',1);values[name]=int(value)
    return {'monotonic_ns':time.monotonic_ns(),'user_seconds':u.ru_utime,
            'system_seconds':u.ru_stime,'max_rss_kib':u.ru_maxrss,
            'input_blocks':u.ru_inblock,'output_blocks':u.ru_oublock,'proc_io':values}

def delta(a,b):
    return {'wall_ns':b['monotonic_ns']-a['monotonic_ns'],
            'user_seconds':b['user_seconds']-a['user_seconds'],
            'system_seconds':b['system_seconds']-a['system_seconds'],
            'input_blocks':b['input_blocks']-a['input_blocks'],
            'output_blocks':b['output_blocks']-a['output_blocks'],
            'max_rss_kib':b['max_rss_kib'],
            'proc_io_delta':{k:b['proc_io'][k]-a['proc_io'][k] for k in a['proc_io']},
            'CPU_IO_separate':True,'page_cache_reset_or_flush':False}

class ReadAudit:
    def __init__(self):
        self.active=False;self.counts={};self.paths=set()
        sys.addaudithook(self.event)
    def event(self,event,args):
        if self.active and event=='open' and len(args)>=3 and isinstance(args[0],(str,bytes)):
            p=os.fsdecode(args[0]);flags=args[2]
            if p in self.paths and type(flags) is int and flags & os.O_ACCMODE == os.O_RDONLY:
                self.counts[p]=self.counts.get(p,0)+1
    def begin(self,root,index):
        self.paths={str(Path(root)/'blobs'/(h+'.zlib')) for h in index['blobs']}
        self.paths.update(str(Path(root)/'entries'/x['name']) for x in index['entries'])
        self.counts={};self.active=True
    def end(self):
        self.active=False
        return {'readonly_open_attempts':dict(self.counts),
                'all_CAS_and_entry_files_opened':self.paths<=set(self.counts),
                'scope':'open audit plus successful original SHA/EOF path; not an invented byte counter'}

class ReadCallTimer:
    """Observed C read-call duration, separate from SHA/decoder/graph code.

    This is not a claim that wall-minus-CPU measures pure disk waiting.
    Kernel copy time, cached reads and OS waiting all belong to the observed
    read call. The same observer is enabled for all six performance passes.
    """
    def __init__(self):
        self.stack=[];self.wall_ns=0;self.cpu_ns=0;self.calls=0
        self.entered=0;self.exceptions=0;self.rebound=0;self.error=None
        self.callback=self.event
    def event(self,frame,event,arg):
        if event not in ('c_call','c_return','c_exception') or self.error is not None:return
        name=getattr(arg,'__name__','')
        owner=getattr(arg,'__self__',None)
        module=getattr(arg,'__module__','')
        observed_name=getattr(owner,'name',None)
        if type(observed_name) is str and observed_name.startswith('/proc/'):return
        if not (name in ('read','readall','readinto','read1') and (
                module in ('posix','os') or type(owner).__module__=='_io')):return
        if event=='c_call':
            # CPython 3.12 can freshly bind a method descriptor for EACH event.
            # Keep receiver/frame references; the temporary wrapper is diagnostic.
            self.stack.append((frame,owner,name,module,arg,time.perf_counter_ns(),time.process_time_ns()))
            self.entered+=1
        else:
            if not self.stack:
                self.error={'event':event,'name':name,'module':module,'reason':'unmatched read exit'}
                return
            prior,receiver,method,namespace,wrapper,wall,cpu=self.stack[-1]
            if not (prior is frame and receiver is owner and method==name and namespace==module):
                self.error={'event':event,'name':name,'module':module,'reason':'read LIFO identity mismatch'}
                return
            self.stack.pop();self.calls+=1
            self.exceptions+=int(event=='c_exception')
            self.rebound+=int(wrapper is not arg)
            if not self.stack:
                self.wall_ns+=time.perf_counter_ns()-wall
                self.cpu_ns+=time.process_time_ns()-cpu
    def start(self):
        if sys.getprofile() is not None:raise ValueError('No preexisting profiler to override')
        sys.setprofile(self.callback)
    def stop(self):
        owned=sys.getprofile() is self.callback
        sys.setprofile(None)
        if not owned:raise ValueError('Complete read-call observer remained installed')
        if self.error is not None:raise ValueError('Complete read-call event matching: '+repr(self.error))
        if self.stack or self.entered!=self.calls:raise ValueError('Complete read-call timing stack')
        return {'C_read_calls':self.calls,'read_call_wall_ns':self.wall_ns,
                'read_call_process_cpu_ns':self.cpu_ns,
                'C_read_calls_entered':self.entered,'C_read_exceptions':self.exceptions,
                'method_wrapper_rebindings':self.rebound,'open_read_calls':len(self.stack),
                'event_match':'same frame and receiver identity, exact method name/module, LIFO',
                'scope':'C read operations, including cached copies; not pure physical-disk wait',
                'same_profiler_on_original_cold_warm':True}

def original_with_audit(store,guard):
    a=sample()
    for pin in store.blobs.values():
        guard();RetainedView.raw(store,pin)
    b=sample()
    answer=store.readback_all()
    guard();c=sample()
    return answer,{'mandatory_full_CAS_audit':delta(a,b),'original_readback_all':delta(b,c),
                   'baseline_includes_explicit_full_CAS_gate':True}

def clone(root,target,index,guard):
    io.directory(target,exclusive=True);io.directory(target/'blobs');io.directory(target/'entries')
    for h,pin in index['blobs'].items():
        name='blobs/'+h+'.zlib';body=io.read(Path(root)/name,16<<20,pin['compressed'],guard)
        io.write(target/name,body,16<<20,guard)
    for entry in index['entries']:
        name='entries/'+entry['name'];body=io.read(Path(root)/name,8<<20,entry,guard)
        io.write(target/name,body,8<<20,guard)
    return json.loads(json.dumps(index))
