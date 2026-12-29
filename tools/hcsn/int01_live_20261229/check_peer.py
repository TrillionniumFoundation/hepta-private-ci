"""Local IPC numerical check only. The acknowledgement is a transport fixture with no owner rights."""
from build_peer import build,sha,need,checked,canonical,SIZES
from normalize import FRAMES
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import tempfile


def probe(repo,assets,size):
    worker,_=build(repo,assets,size)
    original=json.loads(checked(repo/f'research/hcsn_physical_frames_20261229/{size}.json',FRAMES[size]))
    env={**os.environ,'OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
    primary=[]
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'worker.py'
        p.write_bytes(worker)
        with subprocess.Popen([sys.executable,'-I','-B','-u',str(p)],cwd=tmp,env=env,
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
            def ask(row):
                child.stdin.write(canonical(row)+b'\n')
                child.stdin.flush()
                return json.loads(child.stdout.readline(8192))
            prior='0'*64
            for age in original['generations']:
                for row in age['steps']:
                    request=dict(op='prepare',generation=age['generation'],index=row['index'],
                                 prior=prior,input_q24=row['input_q24'],weights=age['weights_sha256'],
                                 heads=age['seven_heads_sha256'])
                    need(not ask({**request,'heads':'0'*64})['ok'],'wrong head')
                    data=ask(request)
                    need(data['ok'],'forward')
                    for key in ['index','input_q24','scores_q24','prediction_q24','before','after']:
                        need(data[key]==row[key],key)
                    need(data['hidden']==row['hidden_sha256'] and data['state']==row['state_sha256'],'physical state')
                    need(not ask(request)['ok'],'duplicate')
                    prior=sha(b'test-only:'+canonical(request))
                    ack=dict(op='ack',seal=data['seal'],anchor=prior,partitions=7)
                    need(not ask({**ack,'partitions':6})['ok'],'incomplete')
                    need(not ask({**ack,'seal':'0'*64})['ok'],'wrong stamp')
                    answer=ask(ack)
                    need(answer['ok'] and answer['state']==row['after'],'IPC')
                    need(not ask(ack)['ok'],'duplicate ACK')
                    primary.append(dict(index=row['index'],generation=age['generation'],hidden=data['hidden'],
                                        state=data['state'],latency_micros=data['latency_micros'],
                                        forward_micros=data['forward_micros'],process_peak_bytes=data['process_peak_bytes']))
            end=ask({'op':'finish'})
            need(end['ok'] and end['calls']==end['commits']==4,'finish')
            need(child.wait(timeout=10)==0,'exit')
    return dict(size=size,worker=sha(worker),compiled_owner=False,fixture_only=True,actual_forwards=4,
                equal_q24_per_frame=36,equal_hidden_and_recurrent_f32=True,rejections=20,records=primary)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('assets',type=Path)
    p.add_argument('size',choices=SIZES)
    a=p.parse_args()
    print(json.dumps(probe(a.repo,a.assets,a.size),indent=2))
