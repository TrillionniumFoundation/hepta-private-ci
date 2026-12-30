"""A view-only consumer of the *actual* recovered rows. It has no device API."""
from pathlib import Path
import copy
import json
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from av_disk_check import call,tape,check,files


class Preview:
    """Local preview only. The trusted caller obtains both records directly
    from the two worker processes. This is not an authorization primitive.
    """
    def __init__(self):
        self.seen=set()

    def accept(self,first,second,n,elapsed_us,request_effect=False):
        if request_effect:return None,'no effect capability'
        if not first.get('ok') or not second.get('ok'):return None,'worker error'
        if first['service_actions'] or second['service_actions']:return None,'unexpected effect'
        if first['initial'] or second['initial']!=n or second['calls']:return None,'unverified replay'
        if first.get('pending') or second.get('pending'):return None,'pending'
        for k in ['committed','rows','root','definition','anchor_sequence']:
            if first.get(k)!=second.get(k):return None,'changed '+k
        if not second['root'] or second['anchor_sequence']!=2:return None,'missing terminal'
        if first['committed']!=n or len(first['rows'])!=n:return None,'short prefix'
        source=first['definition']
        if source in self.seen:return None,'consumed in this session'
        before='0'*64;proposal=[]
        for idx,row in enumerate(second['rows'],1):
            if row['id']!=idx or row['before']!=before:return None,'adjacency'
            if row['deadline_exceeded'] or row['native'] is None:return None,'cell abstention'
            if row['proposal'] not in range(1,8):return None,'readout'
            proposal.append(row['proposal'])
            before=row['after']
        if not first['new_on_time'] or elapsed_us+n-1>=2_000_000:return None,'late'
        self.seen.add(source)
        return dict(mode='local preview',icons=proposal,executable=False,
                    checkpoint=before,authority='DENY_ALL'),'view only'


def trial(exe,k):
    job=tape(3,k)
    with tempfile.TemporaryDirectory(dir=HERE,prefix='preview-consumer-') as root:
        p=Path(root)/'state';p.mkdir()
        empty,pre_us=call(exe,p,job,'group',0,'audit')
        assert empty['ok']
        start=time.monotonic_ns()
        first,worker_us=call(exe,p,job,'group',3)
        data=files(p)
        second,read_us=call(exe,p,job,'group',0,'audit')
        assert second['ok'] and data==files(p)
        view=Preview()
        elapsed=(time.monotonic_ns()-start+999)//1000
        candidate,reason=view.accept(first,second,3,elapsed)
        elapsed=(time.monotonic_ns()-start+999)//1000
        if candidate is not None and elapsed+2>=2_000_000:
            candidate,reason=None,'late after validation'
        evidence=dict(child=k,committed=first['committed'],pending=first['pending'],
                      preinit_us=pre_us,worker_us=worker_us,readback_us=read_us,
                      elapsed_to_consumer_us=elapsed,receipt_timely=first['new_on_time'],
                      proposed=candidate,consumer=reason,device_calls=0)
        if not first['ok']:return evidence
        pin=check(job,'group',first)
        assert pin==check(job,'group',second)
        if candidate is not None:
            assert not candidate['executable'] and candidate['icons']==[r['proposal'] for r in first['rows']]
            assert view.accept(first,second,3,elapsed)[0] is None
        fail={}
        for test in ['tail','root','order','expired','effect','pending']:
            changed=copy.deepcopy(second)
            if test=='tail':changed['rows'].pop()
            if test=='root':changed['root']='0'*64
            if test=='order':changed['rows'].reverse()
            if test=='pending':changed['pending']=1
            result,why=Preview().accept(first,changed,3,2_000_000 if test=='expired' else elapsed,
                                        request_effect=test=='effect')
            assert result is None
            fail[test]=why
        return dict(evidence,refusals=fail,readout_sha=pin)


if __name__=='__main__':
    if not __debug__:raise SystemExit('requires assertions')
    print(json.dumps([trial(HERE/'target/release/examples',k) for k in (8,12,18)],
                     sort_keys=True,indent=2))
