"""In-memory accounting of public schedule inputs, output and receipts."""
from struct import pack,unpack
from ..direct_repeated.study import check


def encode(values,bits):
    check(bits in (1,2),"bits")
    result = bytearray((len(values)*bits+7)//8)
    for i,x in enumerate(values):
        check(type(x) is int and 0<=x<(1<<bits),"field")
        result[(i*bits)//8] |= x << ((i*bits)%8)
    return bytes(result)


def decode(raw,n,bits):
    check(bits in (1,2) and n>=0 and len(raw)==(n*bits+7)//8,"width")
    fields = [(raw[(i*bits)//8] >> ((i*bits)%8))&((1<<bits)-1) for i in range(n)]
    check(encode(fields,bits)==raw,"padding")
    return fields


def send(seq,payload):
    ask = pack(">I",seq)
    reply = ask+payload
    received = unpack(">I",reply[:4])[0]
    check(received==seq,"echo")
    confirmed = pack(">I",received)
    check(ask==confirmed,"ack")
    return reply[4:],len(ask)+len(reply)+len(confirmed)


def calendar(rows):
    check(len(rows)==8,"participants")
    paid = 0
    all_rows = [rows[0]]
    for c,row in enumerate(rows[1:],1):
        message = pack(">H",len(row))+encode(row,2)
        data,n = send(c,message)
        count = unpack(">H",data[:2])[0]
        recovered = decode(data[2:],count,2)
        check(recovered==row and all(x in (1,2,3) for x in row),"periods")
        paid += n
        all_rows.append(recovered)
    return all_rows,paid


def bitmap(epochs,boundaries):
    check(list(sorted(set(boundaries)))==boundaries,"distinct")
    fields = [int(i in boundaries) for i in range(1,epochs+1)]
    wire = 0
    for c in range(1,8):
        response,n = send(16+c,encode(fields,1))
        recovered = decode(response,epochs,1)
        check([i for i,k in enumerate(recovered,1) if k]==boundaries,"selection")
        wire += n
    return wire
