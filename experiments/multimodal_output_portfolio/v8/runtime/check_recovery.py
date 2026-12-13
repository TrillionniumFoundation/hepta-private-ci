"""Black-box durability and policy checks, no private media or external dependencies."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
from wire import Controller,sha


def rows(ids, probabilities, k):
    return " ".join(f"{i:064x} {a} {1-a}"+' 0'*(14+k)
                    for i,a in zip(ids,probabilities,strict=True))


def begin(policy='post',radius=0.0):
    # Every row prefers a text-video revision costing exactly 193 tiles.
    b=[0]*16
    b[9]=1
    ridge=' 0'*20+' 1'*20+' '+' '.join(map(str,b))+' 0'*320
    return f"{policy} {radius} {sha(b'generator')}"+ridge+' '+rows(range(16),[.5]*8+[1]*8,4)


def expect(c,command,reason):
    assert c.raw(command)==f"ERR {reason}"


def exercise(binary,folder,policy,radius):
    c=Controller(binary,folder)
    sid=sha(f'{policy} {radius}'.encode())
    B=begin(policy,radius)
    prefix=f'B {sid} - '
    expect(c,prefix+B+' future','trailing')
    expect(c,prefix+B.replace('0.5 0.5','0.5 0.6',1),'posterior')
    expect(c,prefix+B.replace('0.5 0.5','NaN 0.5',1),'nonfinite')
    expect(c,prefix+B.replace(f'{2:064x}',f'{1:064x}'),'id_order')
    expect(c,'L '+sid+' -','stage')
    one,res=c.call('B',sid,'-',B)
    assert res[:9]==['MID',*map(str,range(8))]
    expect(c,prefix+B+' 0','conflict')
    assert c.call('B',sid,'-',B)==(one,res)
    second_writer=subprocess.run([binary,folder],input=b'',capture_output=True)
    assert second_writer.returncode!=0
    # Simulate an interrupted write. Recovery only uses installed event links.
    c.close()
    (folder/'pending').write_text('partial')
    c.start()
    assert c.resume(sid,one)==res
    bad=rows(range(1,9),[.5]*8,0)
    expect(c,f'M {sid} {one} {bad}','unissued')
    M=rows(range(8),[.500001]*4+[.5]*4,0)
    expect(c,f'M {sid} - {M}','parent')
    expect(c,f'M {sid} {one} {M} extra','trailing')
    two,selected=c.call('M',sid,one,M)
    expected=range(4,8) if policy=='post' and radius==0 else range(4)
    assert selected[:5]==['LATE',*map(str,expected)]
    assert not (folder/'pending').exists()
    # Replay after successful install and loss of the most recent response.
    c.close()
    c.start()
    assert c.call('M',sid,one,M)==(two,selected)
    expect(c,f'R {sid} {one}','pin')
    other=range(4) if list(expected)==list(range(4,8)) else range(4,8)
    expect(c,f'L {sid} {two} '+rows(other,[.5]*4,7),'unissued')
    L=rows(expected,[.5]*4,7)
    three,plan=c.call('L',sid,two,L)
    assert plan==['EMIT','776',*[str(9 if i in expected else 1 if i<8 else 0) for i in range(16)]]
    chunks=[]
    for i,m in enumerate(map(int,plan[2:])):
        count={0:0,1:512,9:98816}[m]
        hashes=' '.join(sha(f'{i}-{j}'.encode()) for j in range(4))
        chunks.append(f'{i:064x} {m} {count} {hashes}')
    D=' '.join(chunks)
    expect(c,f'D {sid} {three} '+D.replace('98816 ','512 ',1),'receipt')
    expect(c,f'D {sid} {three} '+D[:-1],'digest')
    final,seal=c.call('D',sid,three,D)
    assert seal==['DONE','397312']
    expect(c,f'D {sid} {three} '+D+' 0','conflict')
    c.close()
    c.start()
    assert c.resume(sid,final)==seal
    assert c.call('D',sid,three,D)==(final,seal)
    assert c.call('B',sid,'-',B)==(one,res)
    c.close()
    assert len(list(folder.glob(sid+'.*')))==4
    # Reject a missing interior event and a corrupted stored outcome.
    events=folder/(sid+'.1')
    raw=events.read_bytes()
    for failure in ('missing','corrupt'):
        if failure=='missing':
            events.unlink()
        else:
            events.write_bytes(raw[:-1]+b'!')
        check=subprocess.run([binary,folder],input=f'R {sid} {final}\n'.encode(),capture_output=True)
        assert check.returncode!=0 and not check.stdout


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    binary=Path(sys.argv[1]).resolve()
    for policy,radius in [('pre',0),('post',0),('post',1e-10)]:
        with TemporaryDirectory() as temp:
            exercise(binary,Path(temp),policy,radius)
        print('passed',policy,radius)
