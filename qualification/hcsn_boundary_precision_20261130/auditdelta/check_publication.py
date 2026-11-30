"""Test that idle reports stay private and terminal publication is create-only; GitHub is simulated."""
import copy
import base64
import hashlib
import json
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import final_publish as p
from owner_verify import verify
from final_watch import compact

def main():
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/'supervise.py').write_text('fixture')
        q=root/'rounds/0001';(q/'work').mkdir(parents=True)
        (q/'conclusion.md').write_text('synthetic e2e terminal proof '*10)
        h=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
        es={}
        for x in ('one','two'):
            f=q/'work'/x;f.write_text(x);es[x]=h(f)
        row=dict(round=1,exit_code=0,accepted=True,elapsed_seconds=73000.,summary_sha256=h(q/'conclusion.md'),evidence=es)
        (root/'session-index.jsonl').write_text(json.dumps(row)+'\n')
        seen=verify(root);p.OWNER_SCRIPT=seen['supervisor_sha256'];p.OWNER_SHA=seen['supervisor_sha256']
        att=dict(event='attached',owner_identity_sha256=p.EXPECTED_OWNER,supervisor_sha256=p.OWNER_SCRIPT)
        line=lambda x:json.dumps(x).encode()+b'\n'
        assert p.terminal_event(line(att)) is None
        event=dict(event='target_verified',observed_utc='2000-01-01T00:00:00Z',receipt=compact(seen))
        assert p.terminal_event(line(att)+line(event))==event
        content=p.final_bytes(event,seen)
        forged=copy.deepcopy(event);forged['receipt']['accepted_seconds']-=1
        try:p.final_bytes(forged,seen)
        except ValueError:pass
        else:raise ValueError('forgery accepted')
        early=copy.deepcopy(seen);early['target_met']=False;early['accepted_seconds']=1234.
        early_event=dict(event='owner_stopped_before_target',observed_utc=event['observed_utc'],receipt=compact(early))
        decoded=json.loads(p.final_bytes(early_event,early))
        assert decoded['terminal_status']=='owner_stopped_before_target' and not decoded['target_met']
        remote={};creates=[]
        def fake_gh(exe,argv,data=None):
            if 'PUT' in argv:
                body=json.loads(data);assert body['branch']==p.BRANCH and 'sha' not in body
                assert base64.b64decode(body['content'],validate=True)==content
                assert argv[argv.index('PUT')+1].endswith(p.REPORT_PATH)
                blob=hashlib.sha1(b'blob '+str(len(content)).encode()+b'\0'+content).hexdigest()
                creates.append(blob);remote['sha']=blob
                return CompletedProcess(argv,0,b'{}',b'')
            if '/git/ref/' in argv[0]:return CompletedProcess(argv,0,b'a'*40+b'\n',b'')
            return CompletedProcess(argv,0,(remote['sha']+'\n').encode(),b'') if 'sha' in remote else CompletedProcess(argv,1,b'',b'HTTP 404')
        p.github=fake_gh;p.time.sleep=lambda n:None
        assert p.create_once(content,'fake')['status']=='created_and_read_back'
        assert p.create_once(content,'fake')['status']=='identical_existing'
        remote['sha']='1'*40
        try:p.create_once(content,'fake')
        except ValueError:pass
        else:raise ValueError('collision allowed')
        assert len(creates)==1
        print(json.dumps(dict(synthetic=True,idle_no_publication=True,target_final=True,
                              early_stop_final=True,forgery_rejected=True,exact_readback=True,
                              second_invocation_idempotent=True,collision_refused=True,
                              remote_writes_simulated=len(creates),real_remote_writes=0),sort_keys=True))
if __name__=='__main__':main()
