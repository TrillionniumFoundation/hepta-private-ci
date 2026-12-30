"""V9 code-level tests. Only abstract symbols are edited, never waveforms."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from itertools import combinations,product
import sys,json
if __package__:
    from . import pulse_word as p
else:
    import pulse_word as p

need=p.need
HERE=Path(__file__).resolve().parent
PIN="36bd0fbede185258591a3f4e38038729dd88c084b7f0074f9b0cdfcba8a7ba48"
# Independent specification, indexed by the original decimal digit.
CODE=("44111","41411","41141","41114","14411","14141","14114","11441","11414","11144")
INDEX={s:str(i) for i,s in enumerate(CODE)}


def reference(digits,check):
    tail=str(sum(map(int,digits))%10) if check else ""
    return "".join(CODE[int(d)] for d in digits+tail)


def inverse(symbols,n,check):
    if len(symbols)!=5*(n+int(check)):
        return None
    out=[]
    for i in range(0,len(symbols),5):
        digit=INDEX.get(symbols[i:i+5])
        if digit is None:
            return None
        out.append(digit)
    if check and int(out.pop())!=sum(map(int,out))%10:
        return None
    return "".join(out)


def check_hia(path):
    h=lambda f:sha256(f.read_bytes()).hexdigest()
    need(h(path)==PIN,"manifest")
    root=Path(p.vm.__file__).resolve().parents[1]
    for row in path.read_text().splitlines():
        expected,key=row.split()
        need(h(root/key)==expected,"VM version")
    return dict(manifest=PIN,files={f.name:h(f) for f in
        (Path(p.d.__file__),Path(p.__file__),Path(__file__))})


def flipped(seq,indices):
    x=list(seq)
    for i in indices:
        x[i]="4" if x[i]=="1" else "1"
    return "".join(x)


def vm_tests():
    core=p.core(1,False)
    vm_counts=Counter()
    fives=Counter()
    for tup in product("14?",repeat=5):
        text="".join(tup)
        expected=INDEX.get(text)
        got=p.read(text,1)
        need(got==expected,"all five-token strings")
        fives["valid" if got is not None else "reject"]+=1
    vm_counts["ternary_strings"]=sum(fives.values())
    for digit in range(10):
        value=str(digit)
        need(p.emit(value)==CODE[digit] and p.emit(value,True)==CODE[digit]*2,"decimal map")
        for check in range(10):
            result=p.read(CODE[digit]+CODE[check],1,True)
            need(result==(value if digit==check else None),"checksum")
            vm_counts["all_digit_checksum_pairs"]+=1
    for symbol in (-2**63,-5,-1,0,2,3,5,9,10,2**63-1):
        for j in range(5):
            x=list(map(int,CODE[0]))
            x[j]=symbol
            need(p.run(core,"read_digit",x)["values"]==[-1],"raw symbol")
            vm_counts["raw_bad_symbol"]+=1
        if not 0<=symbol<10:
            need(p.run(core,"emit_digit",[symbol])["values"]==[-1]*5,"raw digit")
            vm_counts["raw_bad_digit"]+=1
    for label in (-1,1,4,5):
        for margin in (-1,0,9999,10000,10001,99999,100000,100001,1000000,1000001):
            expected=label if ((label==1 and margin>=10000) or (label==4 and margin>=100000)) and margin<=1000000 else -1
            need(p.run(core,"symbol",[label,margin])["values"]==[expected],"margin gate")
            vm_counts["raw_margin"]+=1
    for args in (("",False),("1"*22,True),("４",False),("x",False),("0",1),(None,False)):
        try:
            p.emit(*args)
        except ValueError:
            vm_counts["bad_emit_api"]+=1
        else:
            raise ValueError("bad emission")
    for n in (1,3,4,5,21):
        digits="012345678901234567890"[:n]
        for checked in (False,True):
            encoded=p.emit(digits,checked)
            need(encoded==reference(digits,checked) and p.read(encoded,n,checked)==digits,"known framing")
            for size in range(112):
                if size!=len(encoded):
                    need(p.read("1"*size,n,checked) is None,"length")
                    vm_counts["host_length_reject"]+=1
            vm_counts["framed_roundtrips"]+=1
    return dict(counts=dict(vm_counts),ternary=dict(fives))


def row_tests():
    digits="012345678901234567890"
    coded=p.emit(digits,True)
    need(coded==reference(digits,True),"row map")
    valid=list(map(int,coded))
    core=p.core(21,True)
    # Every one-symbol corruption and erasure is checked through the VM.
    for i in range(len(coded)):
        for new in (5-valid[i],-1):
            data=valid.copy()
            data[i]=new
            need(p.run(core,"read",data)["values"]==[-1]*21,"atomic invalid row")
    bad=list(map(int,digits))
    for i in (0,10,20):
        for new in (-2**63,10,2**63-1):
            data=bad.copy()
            data[i]=new
            need(p.run(core,"emit",data)["values"]==[-1]*110,"atomic invalid emitter")
    # Exhaust higher-weight combinatorics with the independent table. These are not VM passes.
    counts={}
    for errors in (1,2,3):
        total=0
        for indices in combinations(range(110),errors):
            need(inverse(flipped(coded,indices),21,True) is None,"symbolic distance")
            total+=1
        counts[str(errors)]=total
    plain_changes=0
    for word in CODE:
        for pair in combinations(range(5),2):
            new=flipped(word,pair)
            plain_changes+=int(new in INDEX)
    need(plain_changes==60,"two substitutions")
    swapped=coded[5:10]+coded[:5]+coded[10:]
    need(sum(a!=b for a,b in zip(swapped,coded,strict=True))==4,"distance-four witness")
    wrong=p.read(swapped,21,True)
    need(wrong=="10"+digits[2:],"whole-digit swap")
    bare=p.emit(digits)
    changed=flipped(bare,(1,2))
    need(p.read(changed,21)=="1"+digits[1:],"plain transposition")
    # A whole-group rotation leaves the checksum unchanged.
    other="012345678901234567890"
    altered=other[1:]+"0"
    need(altered!=other and p.read(coded[5:105]+coded[:5]+coded[105:],21,True)==altered,"rotation")
    return dict(vm_single_reject=110,vm_erasure_reject=110,vm_atomic_bad_emit=9,reference_reject=counts,
        bare_double_flip_pairs=100,bare_silent=plain_changes,plain_swap_silent=True,
        checked_distance=4,checked_whole_group_swap_silent=True,checked_group_rotation_silent=True)


def identity():
    result={}
    for check in (False,True):
        pg=p.core(21,check)
        code=reference("0"*21,check)
        enc=p.run(pg,"emit",[0]*21)
        dec=p.run(pg,"read",list(map(int,code)))
        bad=p.run(pg,"read",[-1]*len(code))
        need(dec["values"]==[0]*21 and bad["values"]==[-1]*21,"read")
        need(enc["program_sha256"]==dec["program_sha256"]==bad["program_sha256"],"receipt")
        result["checked" if check else "plain"]=dict(sha=enc["program_sha256"],
            canonical_bytes=len(pg.canonical_bytes),emit_steps=enc["steps"],read_steps=dec["steps"],
            reject_steps=bad["steps"],symbol_steps=p.run(pg,"symbol",[1,10000])["steps"])
    return result


def run(manifest):
    return dict(schema="pulse.word.code.v1",pin=check_hia(manifest),digits=vm_tests(),row=row_tests(),
                programs=identity(),authentication=False,devices=0)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
