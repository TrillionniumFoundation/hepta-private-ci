"""Local loopback protocol for controlled fixture throughput."""
import socket
from struct import pack,unpack
from ..direct_compose_schema.codec import FORMATS
from ..direct_repeated.study import check

MODES = ("raw","zlib","zstd3","fields_zlib","mixed")
BEGIN,GET,ACK,END,FIN = 249,250,251,252,253
DECISION = 240


def connection(transport):
    if transport=="unix":
        return socket.socketpair(socket.AF_UNIX,socket.SOCK_STREAM)
    check(transport=="tcp","transport")
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1",0))
        listener.listen(1)
        a = socket.create_connection(listener.getsockname(),timeout=30)
        b,_ = listener.accept()
        for peer in a,b:
            peer.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        return a,b


class Stream:
    def __init__(self,peer):
        peer.settimeout(90)
        self.peer = peer
        self.sent = self.got = 0

    def counts(self):
        return self.sent,self.got

    def send(self,data):
        self.peer.sendall(data)
        self.sent += len(data)

    def message(self,n):
        self.send(bytes([n]))

    def receive(self,n):
        check(0<n<=2**20,"frame")
        chunks = bytearray()
        while len(chunks)<n:
            part = self.peer.recv(n-len(chunks))
            if not part:
                raise EOFError("truncated")
            self.got += len(part)
            chunks.extend(part)
        return bytes(chunks)

    def code(self):
        return self.receive(1)[0]

    def read_frame(self,codec,n):
        header = b""
        if codec=="mixed":
            tag = self.code()
            check(tag<len(FORMATS),"tag")
            codec = FORMATS[tag]
            header = bytes([tag])
        if codec=="raw":
            return header+self.receive(n)
        length = self.receive(4)
        return header+length+self.receive(unpack(">I",length)[0])


def difference(start,end):
    return [n-o for o,n in zip(start,end,strict=True)]
