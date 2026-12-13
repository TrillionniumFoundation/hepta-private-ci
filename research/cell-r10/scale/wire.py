"""Local sequenced Unix packets. No listeners, trusted child, one request in flight per socket."""
import json,socket,subprocess,os,sys,time,math,csv
from pathlib import Path
clock=time.perf_counter_ns
cpu=time.process_time_ns
def sample():
    lines=Path('/proc/self/smaps_rollup').read_text().splitlines()
    values={s.split(':')[0]:int(s.split()[1])for s in lines if s.startswith(('Rss:','Pss:'))}
    return dict(pss=values['Pss'],rss=values['Rss'],cpu=cpu())
def encode(data):
    return json.dumps(data,sort_keys=True,separators=(',',':')).encode()
def send(sock,body):
    assert len(body)<=65536
    n=sock.send(body)
    assert n==len(body)
def launch(script,*args):
    left,right=socket.socketpair(type=socket.SOCK_SEQPACKET)
    p=subprocess.Popen([sys.executable,'-B',str(script),str(right.fileno()),*map(str,args)],
                       pass_fds=(right.fileno(),),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
    right.close()
    left.settimeout(30)
    return p,left
def stats(sock):
    send(sock,b'?')
    return json.loads(sock.recv(1024))
def stop(item):
    p,sock=item
    try:
        if p.poll() is None:
            send(sock,b'!')
            p.wait(timeout=15)
    finally:
        sock.close()
    assert p.returncode==0,p.returncode
def quant(v,q):
    assert v
    return sorted(v)[max(0,math.ceil(len(v)*q/100)-1)]
def save(path,rows):
    assert rows and set(rows[0])
    with path.open('x')as out:
        w=csv.DictWriter(out,fieldnames=tuple(rows[0]),lineterminator='\n')
        w.writeheader()
        for row in rows:
            assert row.keys()==rows[0].keys()
            w.writerow(row)
