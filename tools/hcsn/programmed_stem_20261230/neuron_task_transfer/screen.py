"""Xvfb-only second application. Every observation reopens the log from a different process."""
from pathlib import Path
import base64,json,os,select,subprocess,sys,tempfile
from contextlib import contextmanager
from collections import Counter
import protocol as P

HOME=Path(__file__).resolve().parent
need=P.require
FLAGS=['-Xms12m','-Xmx96m','-XX:+UseSerialGC','-XX:ActiveProcessorCount=2',
       '-XX:TieredStopAtLevel=1','-XX:-UsePerfData','-XX:ReservedCodeCacheSize=32m',
       '-XX:CompressedClassSpaceSize=32m','-Dsun.java2d.xrender=false']


def xdo(*args):
    return subprocess.check_output(['xdotool',*args],text=True,timeout=30).strip()


def answer(p,wait=12):
    need(select.select([p.stdout],[],[],wait)[0])
    line=p.stdout.readline().decode('ascii')
    need(line and len(line)<512)
    return line.removesuffix('\n')


@contextmanager
def board(folder,s,stop,grants,witness,drift=False):
    pipe=os.environ.get('PRIVATE_BOARD')=='isolated-pipe'
    cmd=['java','-Djava.awt.headless='+str(pipe).lower(),*FLAGS,'-Djdk.net.hosts.file='+str(folder.parent/'test.hosts'),'-Duser.home='+str(folder),'-Djava.io.tmpdir='+str(folder),'-cp',str(folder.parent),'App']
    p=subprocess.Popen(cmd,cwd=folder,bufsize=0,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    try:
        p.stdin.write((f'{s}{stop}\n'+' '.join(grants)+'\n'+base64.b64encode(witness).decode('ascii')+'\n').encode('ascii'))
        p.stdin.flush()
        if not pipe:
            p.stdin.close()
        if drift:
            need(answer(p,90)=='DRIFT' and p.wait(timeout=30)==73)
            yield None
            return
        need(answer(p,180)==f'READY {witness.count(bytes([10]))}')
        if not pipe:
            window=xdo('search','--onlyvisible','--name','^HCSN Private Draft Board$')
            need(window.isdecimal())
            name,x,y=answer(p).split()
            need(name=='FIELD' and x.isdecimal() and y.isdecimal())
            xdo('mousemove',x,y,'click','1')
            need(answer(p)=='CLICK true')
            # AWT can keep X keyboard focus on its proxy child. Pin the native focus
            # observed immediately after the private field reports a successful click.
            focus=xdo('getwindowfocus','-f')
            need(focus.isdecimal() and int(focus)>1)
        def send(ticket,interruption=0):
            need(1<=len(ticket)<=9 and ticket.isascii() and ticket.isdecimal())
            if pipe:
                p.stdin.write((ticket+'\n').encode('ascii'))
                p.stdin.flush()
            else:
                need(xdo('getwindowfocus','-f')==focus)
                need(xdo('search','--onlyvisible','--name','^HCSN Private Draft Board$')==window)
                xdo('type','--delay','35',ticket)
                xdo('key','Return')
            if interruption:
                need(p.wait(timeout=45)==70+interruption and not p.stdout.read())
                return None
            return answer(p)
        yield send
    finally:
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=15)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        p.stdout.close()
        if not p.stdin.closed:
            p.stdin.close()


def session(folder,s,plan):
    folder.mkdir()
    print('opening independent session',s,file=sys.stderr,flush=True)
    log=folder/'book.log'
    part=folder/'book.part'
    grants=[rec['ticket'] for rec in plan]
    initial=dict(sha256=P.h(b''),seq=0,revision=0,serial=0,depth=0,rows=[])
    book=b''
    accepted=[]
    counts=Counter()
    reads=[]
    def check(n):
        obs=json.loads(subprocess.check_output(
            ['/usr/bin/python3','-B',str(HOME/'observer.py'),str(s)],cwd=folder,timeout=30))
        require=initial if n==0 else plan[n-1]['view'] if n>0 else dict(invalid=True)
        need(obs==require)
        reads.append(P.digest(obs))
        if n>=0:
            need(log.read_bytes()==book)
        return obs

    def add(i,text):
        nonlocal book
        need(len(accepted)==i)
        event=plan[i]
        if text is not None:
            need(text==event['receipt'])
        book+=event['receipt'].encode('ascii')+b'\n'
        probe=check(i+1)
        accepted.append(dict(step=i+1,outcome=event['outcome'],ledger=probe['sha256'],
                             status='readback' if text is None else 'ack',after=P.digest(probe['rows'])))

    def refuse(send,ticket,why,n):
        need(send(ticket)=='REJECT')
        check(n)
        counts[why]+=1

    with board(folder,s,1,grants,book) as send:
        print('initial Java app ready',s,file=sys.stderr,flush=True)
        check(0)
        first=grants[0]
        for name,corrupt in (
                ('truncated',first[:-1]),('foreign',str(3-s)+first[1:]),
                ('revision',first[:3]+'01'+first[5:]),
                ('target',first[:6]+str(int(first[6])^1)+first[7:]),
                ('action',first[:5]+'6'+first[6:]),('jump',grants[1])):
            refuse(send,corrupt,name,0)
        send(first,1)
    need(part.read_bytes()==(plan[0]['receipt']+'\n').encode('ascii'))
    check(0)
    counts['not_committed']+=1

    with board(folder,s,2,grants,book) as send:
        need(not part.exists())
        check(0)
        send(first,2)
    add(0,None)
    print('two boundaries passed',s,file=sys.stderr,flush=True)
    counts['commit_no_ack']+=1

    with board(folder,s,0,grants,book) as send:
        check(1)
        refuse(send,first,'replay',1)
        for i in (1,2):
            add(i,send(grants[i]))
            refuse(send,grants[i],'replay',i+1)
        # Test drift while running. Mutate only this instance's disposable log.
        log.write_bytes(book[:-1])
        check(-1)
        need(send(grants[3])=='DRIFT' and log.read_bytes()==book[:-1])
        counts['live_drift']+=1
    with board(folder,s,0,grants,book,drift=True):
        need(log.read_bytes()==book[:-1])
        counts['restart_drift']+=1
    log.write_bytes(book)
    check(3)
    # The wire equals the supplied permit but references the wrong undo target.
    bad=grants.copy()
    bad[3]=bad[3][:-2]+'01'
    with board(folder,s,0,bad,book) as send:
        refuse(send,bad[3],'incorrect_top',3)

    with board(folder,s,0,grants,book) as send:
        check(3)
        for i in range(3,12):
            add(i,send(grants[i]))
            refuse(send,grants[i],'replay',i+1)
        need(not check(12)['rows'] and not part.exists())
    need(len(accepted)==12 and not check(12)['rows'])
    print('verified',s,len(reads),file=sys.stderr,flush=True)
    return dict(session=s,events=accepted,checks=len(reads),check_chain=P.digest(reads),controls=counts)


def run():
    if os.environ.get('PRIVATE_BOARD')=='isolated-pipe':
        need('DISPLAY' not in os.environ)
    else:
        need(os.environ.get('PRIVATE_BOARD')=='isolated-v1' and 'xvfb-run' in os.environ['XAUTHORITY'])
        need(os.environ['DISPLAY'].startswith(':') and os.environ['DISPLAY'][1:].isdecimal())
    root=Path.cwd().resolve()
    need(root.parent==HOME and root.name.startswith('test-') and (root/'App.class').is_file())
    out=[]
    for i,rec in enumerate(P.plans(),1):
        out.append(session(root/f'only{i}',i,rec))
    return P.envelope(sessions=out,external_actions=0)


def launch(pipe=False):
    with tempfile.TemporaryDirectory(dir=HOME,prefix='test-') as name:
        d=Path(name)
        (d/'test.hosts').write_text('127.0.0.1 localhost\n')
        env=dict(HOME=name,TMPDIR=name,PATH='/usr/bin:/bin',LANG='C.UTF-8',
                 PRIVATE_BOARD='isolated-v1',XDG_CONFIG_HOME=name,XDG_CACHE_HOME=name,XDG_DATA_HOME=name)
        if not pipe:
            config=d/'fonts.conf'
            config.write_text('<fontconfig><dir>/usr/share/fonts/truetype/dejavu</dir><cachedir prefix="xdg">fontconfig</cachedir></fontconfig>')
            env['FONTCONFIG_FILE']=str(config)
        subprocess.run(['javac','-J-XX:ActiveProcessorCount=2','-J-Xmx128m','-J-XX:+UseSerialGC','--release','8','-Xlint:-options','-encoding','UTF-8','-d',name,
                        str(HOME/'App.java')],cwd=d,env=env,timeout=300,check=True)
        cmd=['/usr/bin/xvfb-run','-a','-e',str(d/'xvfb.log'),'-s','-screen 0 1280x740x24 -noreset -nolisten tcp',
             '/usr/bin/python3','-B',str(HOME/'screen.py'),'--private']
        if pipe:
            cmd=cmd[-4:]
            env['PRIVATE_BOARD']='isolated-pipe'
        print("launching private test",file=sys.stderr,flush=True)
        proc=subprocess.run(cmd,cwd=d,env=env,timeout=2700,capture_output=True)
        sys.stderr.buffer.write(proc.stderr)
        if (d/'driver-error.log').exists():
            print((d/'driver-error.log').read_text(),file=sys.stderr,flush=True)
        proc.check_returncode()
        data=json.loads((d/'receipt.json').read_bytes())
        need(P.canonical(data)==(d/'receipt.json').read_bytes())
    need(not d.exists())
    return data


if __name__=='__main__':
    need(sys.argv[1:]==['--private'])
    try:
        data=run()
        with Path('receipt.json').open('xb') as f:
            f.write(P.canonical(data))
    except Exception:
        import traceback
        Path('driver-error.log').write_text(traceback.format_exc())
        raise
