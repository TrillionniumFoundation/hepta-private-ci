"""All inputs are generated locally. No labels, recordings or hidden examples."""
from pathlib import Path
from contextlib import closing,contextmanager
from concurrent.futures import ThreadPoolExecutor
import os,json,hashlib,sys,subprocess,time,tempfile,base64,selectors,resource,threading
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_life as lifecycle
from av_life import need,draft
WORKER=ROOT/'av_life.py'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def receive(p):
    with selectors.DefaultSelector()as poll:
        poll.register(p.stdout,selectors.EVENT_READ)
        need(poll.select(25))
        msg=p.stdout.readline()
    if not msg:raise RuntimeError('worker failed')
    return json.loads(msg)

class Lab:
    def __init__(self,home,source,q):
        self.home=home;self.source=source;self.q=q;self.g=0
        self.kills=0;self.launched=0;self.countlock=threading.Lock()
    def start(self,op,point='none',q=None,g=None,flag=None,source=None):
        with self.countlock:self.launched+=1
        p=subprocess.Popen([sys.executable,'-I','-B',str(WORKER),str(self.home),
            str(source or self.source),str(self.g if g is None else g),op,
            lifecycle.EXPLICIT[op]if flag is None else flag,point],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            if q is None:q={}if op=='revoke'else self.q
            p.stdin.write(json.dumps(q,separators=(',',':')).encode()+b'\n');p.stdin.flush()
            return p
        except BaseException:
            if p.poll()is None:p.kill()
            p.communicate(timeout=5);raise
    @staticmethod
    def result(p):
        try:
            ans=receive(p)
            out,err=p.communicate(timeout=7)
            need(not out and not err and p.returncode==0)
            return ans['result']
        finally:
            if p.poll()is None:p.kill();p.communicate(timeout=5)
    def call(self,op,**kw):
        return self.result(self.start(op,**kw))
    @contextmanager
    def paused(self,op,point):
        p=self.start(op,point)
        try:
            need(receive(p)=={'pause':point})
            yield p
        finally:
            if p.poll()is None:
                p.kill();p.communicate(timeout=5);need(p.returncode==-9);self.kills+=1
    def kill(self,op,point):
        with self.paused(op,point):pass
    def racing(self,op,n):
        lock=threading.Barrier(n)
        def invoke(i):
            lock.wait(timeout=7)
            return self.call(op)
        with ThreadPoolExecutor(max_workers=n)as pool:
            answers=list(pool.map(invoke,range(n)))
        return {k:answers.count(k)for k in sorted(set(answers))}
    def snap(self,g=None):
        if g is None:g=self.g
        with closing(lifecycle.connect(self.home))as c:
            c.execute('BEGIN')
            key=lifecycle.request_scope(c,self.home,self.source,g)
            phase,plan,im,n,bad,valid=lifecycle.read_state(c,key,g)
            cnt=c.execute('SELECT COUNT(*) FROM receipt WHERE g=?',(g,)).fetchone()[0]
            if phase in ('closed','closing'):need(plan==im==bytes(32))
            return [phase,n,bad,int(valid),cnt]
    def init(self):
        rows=self.q['rows'];self.g+=1;g=self.g;path=self.source
        draft.ok(path,rows,g,'stage',draft.STAGE,'Pending')
        if g==1:lifecycle.setup(self.home,path)
        need(self.call('arm')=='refused')
        draft.ok(path,rows,g,'approve',draft.APPROVE,'Approved')
        draft.ok(path,rows,g,'write',draft.COMMIT,'Draft')
    def origin_end(self,interrupt=False):
        g=self.g;rows=self.q['rows'];path=self.source
        if interrupt:draft.interrupt(path,rows,g,'stop_withdraw',draft.WITHDRAW,'verify','')
        else:draft.ok(path,rows,g,'withdraw',draft.WITHDRAW,'Withdrawn')
        ack=draft.ok(path,rows,g,'status',state='Withdrawn')
        need(not ack['visible_rows'] and not ack['approval'])
        need(self.call('read')=='refused')
    def publish(self):
        need(self.call('arm')=='armed'and self.call('show')=='new')
        need(self.snap()==['ready',1,0,1,1])
    def damage(self,which):
        with closing(lifecycle.connect(self.home))as c:
            c.execute('BEGIN IMMEDIATE')
            c.execute({'proof':'UPDATE receipt SET ref=zeroblob(32) WHERE g=?',
                       'missing':'DELETE FROM receipt WHERE g=?',
                       'authority':'UPDATE life SET seal=zeroblob(32) WHERE g=?'}[which],(self.g,))
            need(c.execute('SELECT changes()').fetchone()[0]==1)
            c.execute('COMMIT')
def run(phone,elf,flag):
    os.umask(0o077);need(flag=='--synthetic-preview-lifetime')
    started=time.perf_counter();cpu=time.process_time()
    frozen=json.loads((ROOT/'av_joint_lock.json').read_text())
    need(sha(phone/'hia_q38.py')==frozen['engine']and sha(elf)==frozen['native'])
    need(all(sha(ROOT/p)==v for p,v in frozen['files'].items()))
    sys.path.insert(0,str(phone))
    from hia_q38 import CarryNative
    import av_joint_check as joint
    h=CarryNative(elf)
    board=joint.ink.Strap(h)
    def encoded(c,n):return base64.b64encode(board.png(c,n)).decode()
    rows=[[2,2]for _ in range(120)]
    q=dict(rows=rows,i=0,png=encoded(2,2))
    other=encoded(3,5)
    raw=base64.b64decode(q['png']);need(raw!=base64.b64decode(other))
    head=json.loads(subprocess.check_output([lifecycle.HEAD,'--exhaustive']))
    need(head=={'vectors':4096,'positive':32,'negative':4064})
    for b in (bytes(34),bytes([1,128])+bytes(32),bytes([1,127])+bytes(33)):
        p=subprocess.run([lifecycle.HEAD,'--numeric-synthetic-only'],input=b,capture_output=True)
        need(p.returncode==2 and not p.stdout)
    results=dict(head=head,invalid_numeric_inputs_denied=3,external_actions=0,labels=0,synthetic_only=True)
    ready=['ready',1,0,1,1];armed=['armed',0,0,1,0];closing_=['closing',1,0,1,0]
    closed=['closed',1,0,1,0];damaged=['closed',1,1,1,0]
    with draft.temporary()as source,tempfile.TemporaryDirectory(dir=ROOT,prefix='av-view-')as tmp:
        lab=Lab(Path(tmp),source,q);call=lab.call
        lab.init()
        need(call('arm',flag='')=='refused'and call('read')=='refused')
        lab.kill('arm','pre_arm');need(lab.snap()[0]=='none')
        lab.kill('arm','post_arm');need(lab.snap()==armed and call('arm')=='armed_already')
        need(call('read')=='refused')
        lab.kill('show','pre_commit');need(lab.snap()==armed)
        lab.kill('show','post_commit');need(lab.snap()==ready)
        need(call('show')=='stable'and call('read')=='read')
        lab.kill('read','reading')
        need(call('read')=='read'and lab.snap()==ready)
        for changed in [dict(q,i=1),dict(q,rows=draft.changed(rows)),dict(q,png=other)]:
            need(call('read',q=changed)=='refused'and call('show',q=changed)=='refused')
        need(call('read',g=2)=='refused'and call('revoke',flag='')=='refused')
        need(call('revoke',q=q)=='refused')
        with draft.temporary()as foreign:
            draft.ok(foreign,rows,1,'stage',draft.STAGE,'Pending')
            draft.ok(foreign,rows,1,'approve',draft.APPROVE,'Approved')
            draft.ok(foreign,rows,1,'write',draft.COMMIT,'Draft')
            need(call('read',source=foreign)=='refused'and call('revoke',source=foreign)=='refused')
            draft.ok(foreign,rows,1,'withdraw',draft.WITHDRAW,'Withdrawn')
        need(lab.snap()==ready)
        results['view']={'completed_png_reads_in_initial_retries':2,'reference_commits':1,'killed_inside_open_view':1,
              'wrong_index_or_bodies_blocked':6,'identical_foreign_source_blocked':2}
        lab.kill('revoke','pre_freeze')
        need(lab.snap()==ready and call('read')=='read')
        lab.kill('revoke','post_freeze')
        need(lab.snap()==closing_ and call('read')=='refused'and call('show')=='refused')
        lab.kill('revoke','pre_close')
        need(lab.snap()==closing_ and call('read')=='refused')
        lab.kill('revoke','post_close')
        need(lab.snap()==closed and call('revoke')=='closed_already')
        need(call('read')=='refused'and call('arm')=='refused')
        results['withdrawal_cuts']=dict(before_freeze_read_still_possible=True,after_freeze_blocked=True,
            before_final_commit_blocked=True,after_final_commit=lab.snap(),replayed_without_new_grant=True)
        lab.origin_end()
        lab.init();lab.publish()
        with lab.paused('read','admitted')as p:
            need(call('revoke')=='draining'and lab.snap()==closing_)
            draft.denied(source,rows,lab.g,'withdraw',draft.WITHDRAW,'writer_busy')
            p.stdin.write(b'ok\n');p.stdin.flush()
            need(lab.result(p)=='refused')
        need(call('revoke')=='closed'and lab.snap()==closed)
        results['admitted_before_withdraw']=dict(freeze='draining',callback_started=False,closed=True)
        lab.origin_end()
        lab.init();lab.publish()
        with lab.paused('read','reading'):
            need(call('revoke')=='draining'and lab.snap()==closing_)
            draft.denied(source,rows,lab.g,'withdraw',draft.WITHDRAW,'writer_busy')
            need(call('read')=='busy'and call('revoke')=='draining')
        need(call('read')=='refused'and call('revoke')=='closed'and lab.snap()==closed)
        results['open_before_withdraw']=dict(already_open=True,concurrent_reader='busy',draining_replies=2,
            killed_holder=True,after_release_blocked=True,closed=True)
        lab.origin_end()
        lab.init();lab.publish();need(call('read')=='read')
        lab.origin_end(interrupt=True)
        need(lab.snap()==ready and call('show')=='refused')
        results['reverse_order']=dict(rust_withdraw_after_write_killed=True,
            local_reference_after_upstream_end=1,read_refused=True)
        lab.init();lab.publish()
        before=draft.image(source)
        need(call('revoke',g=4)=='closed'and lab.snap(4)==closed)
        need(before==draft.image(source)and lab.snap()==ready and call('read')=='read')
        results['reverse_order'].update(later_generation_unaffected=True,old_reference_after_cleanup=0)
        lab.damage('proof')
        need(call('read')=='refused'and call('show')=='refused')
        lab.origin_end(interrupt=True)
        before=draft.image(source)
        lab.kill('revoke','post_freeze')
        need(lab.snap()==['closing',1,1,1,0]and call('revoke')=='closed'and lab.snap()==damaged)
        need(before==draft.image(source))
        results['corrupt_receipt']=dict(rejected_while_live=True,removed_during_freeze=True,
            receipt_damage_recorded=True,reopened=lab.snap(),owner_unchanged=True)
        lab.init();lab.publish();lab.damage('missing')
        need(call('read')=='refused'and call('revoke')=='closed'and lab.snap()==damaged)
        lab.origin_end()
        results['missing_receipt']=dict(ended=True,receipt_damage_recorded=True)
        lab.init()
        need(call('revoke')=='closed'and call('arm')=='refused'and call('show')=='refused')
        need(lab.snap()==['closed',0,0,1,0])
        lab.origin_end()
        results['cancel_before_opt_in']=lab.snap()
        races=[]
        for _ in range(3):
            lab.init();need(call('arm')=='armed')
            show=lab.racing('show',4)
            need(show.get('new')==1 and set(show)<={'new','busy','stable'}and lab.snap()==ready)
            end=lab.racing('revoke',4)
            need(end.get('closed')==1 and set(end)<={'closed','closed_already','draining'}and lab.snap()==closed)
            need(call('read')=='refused')
            races.append(dict(show=show,revoke=end))
            lab.origin_end()
        results['four_worker_races']=races
        # Drop a terminal row in a disposable test. All replays must fail.
        lab.init();lab.publish()
        need(call('revoke')=='closed' and call('read')=='refused')
        with closing(lifecycle.connect(lab.home))as c:
            c.execute('DELETE FROM life WHERE g=?',(lab.g,))
            need(c.execute('SELECT changes()').fetchone()[0]==1)
        need(call('arm')=='refused' and call('show')=='refused' and call('read')=='refused')
        need(call('revoke')=='refused')
        lab.origin_end()
        results['lost_terminal_row']=dict(reactivation_denied=True,read_denied=True,false_close_denied=True)
        lab.init();lab.publish();lab.damage('authority')
        need(call('read')=='refused'and call('revoke')=='refused'and call('arm')=='refused')
        lab.origin_end()
        with closing(lifecycle.connect(lab.home))as c:
            remain=c.execute('SELECT COUNT(*) FROM receipt').fetchone()[0]
            need(remain==1)
            need(c.execute("SELECT COUNT(*) FROM life WHERE phase='closed'").fetchone()[0]==lab.g-2)
            need(c.execute('SELECT MAX(length(image_hash)),MAX(length(plan)) FROM life').fetchone()==(32,32))
        files=list(lab.home.iterdir())
        need(sorted(p.name for p in files)==['reader','state.sqlite'])
        need(all(p.stat().st_mode&0o077==0 and raw not in p.read_bytes()for p in files))
        results['damaged_authority']=dict(quarantined_reference=remain,auto_cleanup=False,read_refused=True)
        results.update(generations=lab.g,workers=lab.launched,consumer_sigkill=lab.kills,
            rust_sigkill=2,private_store_bytes=sum(p.stat().st_size for p in files),
            stored_media_columns=0,owner_mode_only=True)
    need(not list(ROOT.glob('av-view-*'))and not list(ROOT.glob('av-local-draft-*')))
    results.update(head_binary=sha(lifecycle.HEAD),draft_binary=sha(draft.BIN),
        native_q38_calls=h.calls,elapsed=time.perf_counter()-started,cpu=time.process_time()-cpu)
    u=resource.getrusage(resource.RUSAGE_CHILDREN)
    results['children_cpu']=u.ru_utime+u.ru_stime
    return results
if __name__=='__main__':
    need(len(sys.argv)==4)
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]),sort_keys=True,indent=2))