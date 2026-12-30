"""Finite post-design controls. All altered proposals and ledgers stay in memory."""
import itertools
import protocol as P
import observer


def local_controls():
    accepted,_,classes,meta=P.verify()
    raw=P.E.packets()[0]
    direct=P.E.readback(raw)
    checked=0
    coherent=0
    for p in accepted:
        i=p['index']
        m=meta[i]
        word=[lane[0] for lane in classes[i]]
        P.require(word==direct[3*i:3*i+3])
        frame=raw[3*i*36*64:(3*i+3)*36*64]
        for wrong in range(7):
            if wrong==word[0]:
                continue
            corrupt=bytearray(frame)
            second=P.E.parity(wrong,word[1],m['session'],m['serial'])
            alt=[wrong,word[1],second]
            P.require(P.E.proposal(m,alt)=='draft' and alt!=P.E.readback(frame))
            checked+=1
            for lane in (0,2):
                start=(36*lane+24)*64
                corrupt[start:start+12*64]=P.E.panel(i,lane,2,alt[lane],'')
            P.require(P.E.level(corrupt,0) and P.E.readback(corrupt)==alt)
            coherent+=1
    clean=ticket_changes=valid=match=0
    for s,session in enumerate(P.plans(),1):
        prefix=b''
        for event in session:
            line=(event['receipt']+'\n').encode('ascii')
            clean+=1
            P.require(observer.inspect(prefix+line,s)==event['view'])
            for index,digit in itertools.product(range(9),range(48,58)):
                if line[index]==digit:
                    continue
                change=line[:index]+bytes([digit])+line[index+1:]
                P.require(change[:9]!=line[:9])
                ticket_changes+=1
                try:
                    altered=observer.inspect(prefix+change,s)
                except (ValueError,IndexError):
                    continue
                valid+=1
                match+=int(altered==event['view'])
            prefix+=line
    P.require(coherent==checked==120 and ticket_changes==1944 and match==0)
    return P.envelope(external_actions=0,clean=clean,ticket_changes=ticket_changes,
                      valid_without_digest=valid,matches_digest=match,
                      distinct_from_intact_direct=checked,changed_direct_on_coherent_raw=coherent,
                      new_native_ticks=0,gui_attempts=0)


def check(write=False):
    raw=P.canonical(dict(local_controls(),source=P.PINS,
                         code=P.h(P.Path(__file__).read_bytes())))+b'\n'
    path=P.ROOT/'CONTROLS.json'
    if write and not path.exists():
        with path.open('xb') as f:
            f.write(raw)
    P.require(path.read_bytes()==raw)
    print('CONTROLS',P.h(raw),len(raw))


if __name__=='__main__':
    check()
