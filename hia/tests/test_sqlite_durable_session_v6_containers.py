"""Four real Docker lifecycle controls for the existing V6 owned-container runner.

Use the already prepared, source-bound V6 toolchain image. This command does not
build another image, execute a producer, or run any product Cargo test. The frozen
legacy failure remains historical evidence outside this normal regression entry.
"""
import argparse
from pathlib import Path
import hashlib,json,os,signal,subprocess,sys,time,traceback,uuid
HIA=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HIA))
import sqlite_durable_session_v6_ci as M
CHILD=HIA/'tests/sqlite_durable_session_v6_container_child.py'

def identity(path):
    data=path.read_bytes()
    return {'path':str(path),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'mode':path.stat().st_mode&511}
def save():
    data=(json.dumps(summary,sort_keys=True,indent=2)+'\n').encode()
    with (ROOT/'summary.json').open('wb') as out:out.write(data);out.flush();os.fsync(out.fileno())
def command(label,args,allowed=(0,)):
    result=subprocess.run(list(map(str,args)),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=20)
    record={'label':label,'argv':list(map(str,args)),'returncode':result.returncode}
    for stream,data in [('stdout',result.stdout),('stderr',result.stderr)]:
        path=ROOT/(label+'.'+stream)
        with path.open('xb') as out:out.write(data);out.flush();os.fsync(out.fileno())
        record[stream]=identity(path)
    summary['commands'].append(record);save()
    assert result.returncode in allowed,(label,record)
    return result.stdout
def inspect(label,identifier):
    return json.loads(command(label,[DOCKER,'inspect','--type','container',identifier]))[0]
def ready(child,mode,name):
    deadline=time.monotonic()+25
    while time.monotonic()<deadline:
        assert child.poll() is None,(mode,child.returncode)
        path=ROOT/mode/'original-v6-source-producer.stdout'
        try:
            if 'container-ready' in path.read_text():return
        except FileNotFoundError:pass
        time.sleep(.05)
    raise AssertionError('fixture container did not become ready: '+mode)

class ParentCancelled(BaseException):
    def __init__(self, signum):
        super().__init__('container control parent received signal '+str(signum))
        self.signum=signum


PARENT_PHASE='idle'
PARENT_SIGNALS=[]


def parent_cancelled(signum,_frame):
    PARENT_SIGNALS.append({'signal':signum,'phase':PARENT_PHASE})
    if PARENT_PHASE=='waiting':
        raise ParentCancelled(signum)


def parent_checkpoint():
    if PARENT_SIGNALS:
        raise ParentCancelled(PARENT_SIGNALS[0]['signal'])


def parent_failure_cleanup(child,case):
    """Stop only this registered fixture after failure/cancellation, never admit it."""
    name=case['container_name']
    prefix=case['mode']+'-parent-cleanup'
    receipt={'schema':'codex.hia.sqlite-v6-controller-cleanup.v1','status':'running',
             'name':name,'image':IMAGE,'child_pid':child.pid,'cleanup_complete':False,
             'parent_signals':list(PARENT_SIGNALS),'terminal_ack':False}
    try:
        if child.poll() is None:
            os.kill(child.pid,signal.SIGTERM)
            receipt['forwarded_signal']=signal.SIGTERM
            try:
                # Cancellation cleanup is not an extended test admission.
                # Normal four-case waits stay 55s; producer limits stay intact.
                child.wait(timeout=130)
            except subprocess.TimeoutExpired:
                receipt['child_cleanup_timed_out']=True
                os.killpg(child.pid,signal.SIGKILL)
                child.wait(timeout=5)
        receipt['child_returncode']=child.returncode
        raw=command(prefix+'-list',[DOCKER,'container','ls','--all','--no-trunc',
                    '--filter','name='+name,'--format','{{.ID}} {{.Names}}'])
        rows=[line.split() for line in raw.decode().splitlines() if line.strip()]
        assert all(len(row)==2 for row in rows)
        ids=[row[0] for row in rows if row[1]==name]
        assert len(ids)<=1
        if not ids:
            receipt['container_absent']=True
        else:
            identifier=ids[0]
            actual=inspect(prefix+'-identity',identifier)
            assert actual['Id']==identifier and actual['Name']=='/'+name
            assert actual['Image']==IMAGE and actual['Config']['Labels'].get('hepta.v6.owner')==name
            assert 'container_id' not in case or case['container_id']==identifier
            receipt['container_id']=identifier
            if actual['State']['Status']=='created':
                command(prefix+'-withdraw',[DOCKER,'rm','--force',identifier])
                assert command(prefix+'-absent',[DOCKER,'container','ls','--all','--no-trunc',
                        '--filter','id='+identifier,'--format','{{.ID}}']).strip()==b''
                receipt['removed_without_terminal_ack']=True
            else:
                if actual['State']['Running']:
                    command(prefix+'-kill',[DOCKER,'kill',identifier])
                waited=int(command(prefix+'-wait',[DOCKER,'wait',identifier]).decode().strip())
                final=inspect(prefix+'-terminal',identifier)
                assert final['Id']==identifier and final['Name']=='/'+name and final['Image']==IMAGE
                assert final['Config']['Labels'].get('hepta.v6.owner')==name
                assert final['State']['Status']=='exited' and not final['State']['Running']
                assert final['State']['Pid']==0 and final['State']['ExitCode']==waited
                receipt.update(terminal_ack=True,exit_code=waited)
        owner_path=ROOT/case['mode']/'owned-container.json'
        if owner_path.exists():
            owner_identity=M.P.regular(owner_path)
            owner=json.loads(M.P.bound_read(owner_path,owner_identity))
            assert owner['name']==name and owner['image']==IMAGE
            assert owner['cleanup_complete'] is True and owner['cleanup_errors']==[]
            receipt['child_owner']=owner_identity
        else:
            assert not ids and 'container_id' not in case, 'child ownership cleanup is unobserved'
            receipt['child_owner_not_created']=True
        assert not receipt.get('child_cleanup_timed_out',False), 'child cleanup exceeded its bound'
        receipt.update(status='cleaned-after-failure',cleanup_complete=True)
    except BaseException as error:
        receipt.update(status='hold',error=repr(error))
        raise
    finally:
        row=M.P.save(ROOT/(prefix+'.json'),receipt)
        case['parent_cleanup']=row


def main():
    global ROOT,DOCKER,IMAGE,summary,REPORT,TOOLCHAIN,PARENT_PHASE
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--toolchain',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    REPORT=args.report.absolute()
    ROOT=REPORT.parent/(REPORT.stem+'.artifacts')
    M.C.require(not REPORT.exists() and not ROOT.exists() and
                not ROOT.resolve().is_relative_to(HIA.parent), 'preserve source and prior controls')
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    ROOT.mkdir(mode=0o700)
    TOOLCHAIN=args.toolchain.resolve(strict=True)
    tool_identity=M.P.regular(TOOLCHAIN)
    toolchain=json.loads(M.P.bound_read(TOOLCHAIN,tool_identity))
    M.C.require(toolchain['schema']==M.SCHEMA and toolchain['status']=='prepared' and
                toolchain['base_image']==M.IMAGE, 'original V6 toolchain was not prepared')
    M.C.require([row['name'] for row in toolchain['commands']]==
                ['prepare-official-toolchain','inspect-official-toolchain'],
                'toolchain command set differs')
    DOCKER=M.docker()
    M.C.require(toolchain['commands'][0]['argv'][0]==str(DOCKER), 'Docker tool differs')
    for path,row in toolchain['input_identities'].items():
        M.C.require(M.P.regular(Path(path))==row,'prepared toolchain input changed')
    IMAGE=toolchain['image_id']
    summary={'schema':'codex.hia.sqlite-v6-container-controls.v1','fixture_only':True,
             'product_tests_executed':False,'source_producer_executed':False,
             'original_producer_budgets_changed':False,'status':'running','passed':False,
             'checks':0,'skipped':0,'automatic_retries':0,'cases':[],'commands':[],
             'toolchain':tool_identity,'parent_signals':PARENT_SIGNALS}
    prior_handlers={number:signal.signal(number,parent_cancelled)
                    for number in (signal.SIGTERM,signal.SIGINT,signal.SIGHUP)}
    PARENT_PHASE='waiting'
    try:
        summary['inputs']={str(p):identity(p) for p in [Path(__file__).resolve(),CHILD,
                               HIA/'sqlite_durable_session_v6_ci.py',HIA/'sqlite_owned_resource_v7_ci.py',
                               HIA/'sqlite_owned_resource_v7_producer.py',TOOLCHAIN]}
        info=json.loads(command('image',[DOCKER,'image','inspect',IMAGE]))
        assert len(info)==1 and info[0]['Id']==IMAGE
        for mode in ('normal','guarded-signal','deadline','pending-start'):
            name='hepta-v6-control-'+uuid.uuid4().hex
            engine=DOCKER
            if mode=='pending-start':
                engine=ROOT/'pending-start-docker'
                script='#!/usr/bin/python3\nimport os,sys,time\nfrom pathlib import Path\n'
                script+='if sys.argv[1:3]==["start","--attach"]:\n Path('+repr(str(ROOT/'pending-start-entered'))+').write_text("ready\\n")\n time.sleep(120)\n'
                script+='os.execv('+repr(str(DOCKER))+',['+repr(str(DOCKER))+',*sys.argv[1:]])\n'
                engine.write_text(script);engine.chmod(0o755)
            with (ROOT/(mode+'-child.stdout')).open('xb') as out,(ROOT/(mode+'-child.stderr')).open('xb') as err:
                PARENT_PHASE='launching'
                case={'mode':mode,'container_name':name}
                summary['cases'].append(case);save()
                child=subprocess.Popen([sys.executable,'-I','-B',str(CHILD),mode,name,str(engine),IMAGE,str(ROOT)],
                                       stdout=out,stderr=err,start_new_session=True)
                try:
                    case['child_pid']=child.pid;save()
                    PARENT_PHASE='waiting'
                    parent_checkpoint()
                    if mode=='guarded-signal':
                        ready(child,mode,name)
                        before=inspect(mode+'-running',name)
                        assert before['State']['Running'] and before['Image']==IMAGE
                        case['container_id']=before['Id']
                        os.kill(child.pid,signal.SIGTERM)
                    elif mode=='pending-start':
                        deadline=time.monotonic()+25
                        while not (ROOT/'pending-start-entered').exists():
                            assert child.poll() is None
                            assert time.monotonic()<deadline
                            time.sleep(.02)
                        before=inspect(mode+'-created',name)
                        assert before['State']['Status']=='created' and before['State']['Pid']==0
                        case['container_id']=before['Id']
                        os.kill(child.pid,signal.SIGTERM)
                    code=child.wait(timeout=55)
                    case['child_returncode']=code
                    result=json.loads((ROOT/mode/'result.json').read_text())
                    owner=json.loads((ROOT/mode/'owned-container.json').read_text())
                    assert owner['cleanup_complete'] is True and owner['cleanup_errors']==[]
                    assert owner['cli_returncode'] is not None
                    case.update(result=identity(ROOT/mode/'result.json'),owner=identity(ROOT/mode/'owned-container.json'))
                    if mode=='normal':
                        assert code==0 and result['status']=='completed' and owner['observed_signals']==[]
                    elif mode=='deadline':
                        assert code==124 and result['status']=='timed_out'
                        assert result['commands'][-1]['timed_out'] is True
                    else:
                        assert code==143 and result['status']=='cancelled'
                        assert any(row['signal']==signal.SIGTERM for row in owner['observed_signals'])
                    if mode=='pending-start':
                        assert owner['removed_without_terminal_ack'] is True
                        assert command(mode+'-verify-absent',[DOCKER,'container','ls','--all','--no-trunc',
                               '--filter','id='+case['container_id'],'--format','{{.ID}}']).strip()==b''
                    else:
                        actual=inspect(mode+'-actual-terminal',owner['container_id'])
                        assert actual['State']['Status']=='exited' and not actual['State']['Running'] and actual['State']['Pid']==0
                        assert actual['State']['ExitCode']==owner['container_state']['ExitCode']
                    case['status']='passed';save()
                finally:
                    PARENT_PHASE='cleanup'
                    if case.get('status')!='passed' or PARENT_SIGNALS or child.poll() is None:
                        parent_failure_cleanup(child,case)
                    PARENT_PHASE='waiting'
                parent_checkpoint()
        assert len(summary['cases'])==4 and all(row['status']=='passed' for row in summary['cases'])
        for path,row in summary['inputs'].items():assert identity(Path(path))==row
        assert M.P.regular(TOOLCHAIN)==tool_identity
        for path,row in toolchain['input_identities'].items():
            assert M.P.regular(Path(path))==row
        parent_checkpoint()
        summary['status']='passed'
        summary['checks']=4
        summary['passed']=True
    except BaseException as error:
        summary.update(status='failed',error=repr(error),traceback=traceback.format_exc())
        raise
    finally:
        PARENT_PHASE='cleanup'
        if PARENT_SIGNALS:
            summary.update(status='cancelled',passed=False,checks=0)
        save()
        M.P.retain(ROOT/'summary.json',REPORT,M.P.regular(ROOT/'summary.json'))
        print(json.dumps({'status':summary['status'],'report':identity(REPORT)}),flush=True)
        for number,handler in prior_handlers.items():
            signal.signal(number,handler)
    parent_checkpoint()


if __name__=="__main__":
    try:
        main()
    except ParentCancelled as error:
        raise SystemExit(128+error.signum)
