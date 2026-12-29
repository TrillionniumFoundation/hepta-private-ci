"""Build two independent messages. The second is derived from the actual first reply."""
import argparse
import base64
import os
from pathlib import Path
import zlib
from witness import raw,tag,request,record,code,need,sha256,json

HERE=Path(__file__).resolve().parent
REPORT=HERE.parents[2]/'research/hcsn_owner_quorum_20261228'
PREVIOUS=Path(os.environ.get('QUORUM_PREVIOUS',REPORT.parent/'hcsn_owner_power_20261228')).resolve()


def profile():
    original=(PREVIOUS/'POWER.json').read_bytes()
    need(sha256(original).hexdigest()=='f5e03df1f04a569f42c4bac9f3725a36f737b4b448d925abbee82c173f3c36c5','POWER')
    r=json.loads(original)
    need(r['before']['pending']==r['pending'] and r['process_exit']==-9 and not r['activated'],'previous cut')
    stream=tag(dict(task='offline-only-power-step-9-v1',domain='denoland/deno:254549617',
                    versions=[1,2],window=[8,9],pending=r['pending'],program=r['binary'],
                    model=r['weights'],inputs=r['inputs'],edit=r['patch']))
    def event(n):
        c=r['committed'][n-1]
        return dict(identity=r['identities'][n-8],intent=r['intents'][n-1],anchor=c['anchor'],
                    journal=c['journal'],frame=c['frame'])
    return dict(stream=stream,old=event(8),new=event(9))


def first(p):
    return dict(step=1,scope=tag(p),ticket=os.urandom(32).hex(),challenge=os.urandom(32).hex())


def confirm(p,ask,result):
    step=ask['step']
    session=result['answer']['session']
    need(code(session) and tag(p)==ask['scope'] and code(ask['challenge']),'task')
    wanted=record(p,session,ask['ticket'])
    def reply(ticket,status):
        q=request(p,session,ticket,ask['challenge'])
        return dict(status=status,session=session,challenge=ask['challenge'],query=tag(q),seq=9,
                    tip=tag(wanted),ticket=ask['ticket'],stream=p['stream'])
    expected=dict(step=step,scope=tag(p),query=tag(ask),answer=reply(ask['ticket'],'stored' if step==1 else 'already'))
    if step==1:
        expected.update(bytes=len(raw(wanted))+len(raw(record(p,session))))
    else:
        need(step==2 and session==ask['session'] and ask['tip']==tag(wanted)
             and ask['ticket']!=ask['other'],'second session')
        expected.update(alternate=reply(ask['other'],'conflict'),initial_tip=tag(wanted),
                        temporary_directory_removed=True)
    need(raw(result)==raw(expected),'reply mismatch')
    return tag(wanted)


def second(p,ask,result):
    tip=confirm(p,ask,result)
    return dict(step=2,scope=tag(p),ticket=ask['ticket'],other=os.urandom(32).hex(),
                challenge=os.urandom(32).hex(),session=result['answer']['session'],tip=tip)


def package(p,q):
    src=(HERE/'witness.py').read_text()+'\n'+(HERE/'remote.py').read_text()
    src+='\nrun_remote('+repr(p)+','+repr(q)+')\n'
    compile(src,'third-site','exec')
    blob=base64.b64encode(zlib.compress(src.encode(),9)).decode()
    return ('import base64,zlib\nexec(zlib.decompress(base64.b64decode('+repr(blob)+')))\n').encode()


def parse(path):
    blob=path.read_bytes().strip()
    if not blob.startswith(b'{'):
        blob,=[z[7:] for z in blob.splitlines() if z.startswith(b'RESULT ')]
    return json.loads(blob)


if __name__=='__main__':
    x=argparse.ArgumentParser(description=__doc__)
    x.add_argument('part',type=int,choices=(1,2))
    x.add_argument('folder',type=Path)
    x.add_argument('job',type=Path)
    a=x.parse_args()
    p=profile()
    q=first(p) if a.part==1 else second(p,parse(a.folder/'REQUEST1.json'),parse(a.folder/'FIRST.json'))
    job=package(p,q)
    with (a.folder/f'REQUEST{a.part}.json').open('xb') as f:
        f.write(raw(q)+b'\n')
    with a.job.open('xb') as f:
        f.write(job)
    print(len(job),sha256(job).hexdigest())
