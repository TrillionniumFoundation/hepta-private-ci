"""Resident wrapper around the pinned R9 definitions, bypassing only its scenario driver."""
from wire import *
import hashlib
def worker(fd,root,side):
    root=Path(root)
    ref=Path(__file__).resolve().parent/'ref9/node.py'
    code=ref.read_bytes()
    assert hashlib.sha256(code).hexdigest()=='db8ad8c3c4e5850c83ac79b30cccc36fbca0bd34a345e2ecb28343343046f5f4'
    body,marker,rest=code.partition(b'print(canon(run()))')
    assert marker and not rest.strip()
    sys.argv[:]=[str(root/'node.py'),side,'resident']
    ns={'__file__':str(root/'node.py')}
    exec(compile(body,str(ref),'exec'),ns)
    if not (root/'book.db').exists():
        book=ns['open_db']()
        ns['origin'](book);book.close()
    sock=socket.socket(fileno=int(fd))
    send(sock,b'R')
    while True:
        data=sock.recv(65536)
        if not data or data==b'!':return
        if data==b'?':
            send(sock,encode(sample()))
            continue
        method,*args=json.loads(data)
        assert method in ('do','freeze','activate','state','content')
        if method in ('state','content'):
            d=ns['open_db']()
            result=ns[method](d);d.close()
        else:
            result=ns[method](*args)
        send(sock,encode(result))
if __name__=='__main__':
    worker(*sys.argv[1:])
