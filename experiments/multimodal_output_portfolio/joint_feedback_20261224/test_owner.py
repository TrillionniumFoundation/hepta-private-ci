"""Frame contract and response binding tests. Needs the --live build."""
import sys
import subprocess
from prepare import sha
from saved import check


def joint(cache):
    return sha(b"hepta.modality-portfolio.latents.v1\0"+
               b"".join(bytes.fromhex(cache[j]) for j in (0,2,1,3)))


def check_frames(binary):
    cache = [sha(bytes([i])) for i in range(4)]
    digest = joint(cache)
    payloads = " ".join(cache)
    def start(policy):
        return f"OPEN 1 4 {sha(b'profile')} {policy} {payloads}\n"
    def ack(mode,version=1,bind=digest,raw=payloads):
        return f"ACK 1 {version} {bind} {mode} {raw}\n"
    def forecast(values):
        return "FORECAST "+digest+" "+" ".join(str(v) for v in values)+"\n"
    def run(text,ok):
        p = subprocess.run([binary],input=text,text=True,capture_output=True,timeout=10)
        if ok:
            check(p.returncode==0 and p.stdout.count("DONE ")==1,"valid request "+p.stderr[:100])
        else:
            check(p.returncode!=0 and "DONE " not in p.stdout and "panicked" not in p.stderr,"refusal")
        return p.stdout
    emit = start("E")+ack(4)
    run(emit,True)
    run(start("0")+ack(0)+ack(4,2),True)
    run(start("A")+forecast([.9]+[.3]*8)+ack(4),True)
    run(start("A")+forecast([.1,.8,.8]+[.3]*6)+ack(0)+forecast([.9]*9)+ack(4,2),True)
    fails = [
        start("E").replace("OPEN 1 ","OPEN 0 "),
        start("E").replace("OPEN 1 4 ","OPEN 1 3 "),
        start("031"),start("4"),start("E")+ack(0),
        start("0")+ack(0,0),start("0")+ack(0,bind=cache[0]),
        start("0")+ack(0,raw=" ".join(cache[::-1])),
        start("0")+ack(0)+ack(0),
        start("E")+ack(4,raw=" ".join(cache[::-1])),
        start("A")+ack(4),start("A")+forecast([.5]*8+["nan"]),
        start("A")+forecast([.5]*9).replace(digest,cache[2]),
        start("A")+forecast([.5]*8), start("E"), "OPEN "+"1"*2050+"\n"]
    for msg in fails:
        run(msg,False)
    return dict(succeeded=4,refused=len(fails))


if __name__=="__main__":
    print(check_frames(sys.argv[1]))
