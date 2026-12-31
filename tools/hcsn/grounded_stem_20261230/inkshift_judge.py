"""After-seal scoring in the custody process, using only the prediction, receipt and original corpus."""
from collections import Counter
from decimal import Decimal
from pathlib import Path
import sys
import json

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from inkshift_custody import key, sha, need, prepare, PIN

INFER = "0bbc57f3df4f9a62216676069c17a2dcbdb52641ee7afe5bd7a1dc3123be95c3"
RANK = "09b9a9506d4d0fc29bc8b1d45b99e0b89ab99eb33536adca806b74fa1a83657e"
OLD = "a14b7193f6a735c6d65f6c125c5b5a140e7afbfc8cc5eb6f6c4c291055b14f83"
NAMES = ("base","align","morph","joint")


def truth(mode, rows):
    labels = []
    for line in rows:
        if mode == "--sem":
            suffix = [Decimal(x.decode("ascii")) for x in line.split()[256:]]
            need(sum(suffix)==1 and len(suffix)==10 and all(x in (0,1) for x in suffix),"one hot")
            labels.append(suffix.index(1))
        else:
            v = Decimal(line.split()[0].decode("ascii"))
            need(v==int(v) and 0<=v<=9,"digit")
            labels.append(int(v))
    if mode == "--usps":
        need(Counter(labels)==dict(enumerate([359,264,198,166,200,160,170,147,166,177])),"USPS distribution")
    return labels


def classify(records,gate):
    answer = []
    for d,m,n in records:
        need(type(d) is type(m) is type(n) is int and 0<=d<=10 and 0<=m<=n<=139264,"integer rank")
        good = m<n and m<=106496 and (n-m)*1000>=120*n
        answer.append(d if not gate or good else 10)
    return answer


def score(digits, base, labels):
    confusion = [[0]*11 for _ in range(10)]
    wrong, abstain, rescued, lost = [], [], [], []
    for i,(d,b,t) in enumerate(zip(digits,base,labels,strict=True)):
        confusion[t][d] += 1
        if d==10:
            abstain.append(i)
        elif d!=t:
            wrong.append(i)
        if d==t and b!=t:
            rescued.append(i)
        if d!=t and b==t:
            lost.append(i)
    hit = sum(confusion[i][i] for i in range(10))
    need(hit+len(wrong)+len(abstain)==len(labels),"coverage")
    return dict(correct=hit,errors=len(wrong),refused=len(abstain),confusion=confusion,
                failure_positions=wrong,withheld=abstain,gains=rescued,losses=lost)


def judge(mode, stamp):
    line = sys.stdin.buffer.readline(400001)
    need(len(line)<=400000 and sha(line)==stamp,"sealed prediction")
    batch = json.loads(line)
    need(key(batch)+b"\n"==line and batch["source"]==INFER,"inference")
    signal,rows = prepare(mode,sys.stdin.buffer.read(3000001))
    need(batch["signal"]==sha(signal),"blind packet")
    logs = batch["vm"]
    need(logs["rank"]==4*len(rows) and logs["bind"]==logs["denied"]==0 and logs["program"]==RANK,"VM")
    output = batch["predictions"]
    need(set(output)==set(NAMES)==set(batch["costs"]) and all(len(v)==len(rows) for v in output.values()),"arms")
    labels = truth(mode,rows)
    profiles = {}
    for name,gate in (("always",False),("selective",True)):
        variants = {k:classify(output[k],gate) for k in NAMES}
        if mode=="--sem":
            raw = (HERE/"semcard_rated.json").read_bytes()
            need(sha(raw)==OLD,"Semeion history")
            orig = json.loads(raw)["batch"]["predictions"]["joint" if gate else "full"]["digits"]
            need(orig==variants["base"],"frozen Semeion decisions")
        profiles[name] = {k:score(v,variants["base"],labels) for k,v in variants.items()}
    a,b,c,d = [profiles["always"][k]["correct"] for k in NAMES]
    return dict(source=PIN[mode][0],signal=batch["signal"],anchor=stamp,n=len(rows),
                evaluation="transfer" if mode=="--usps" else "development",
                primary_delta=d-a,interaction=d-b-c+a,profiles=profiles)


if __name__=="__main__":
    need(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv)==3 and sys.argv[1] in PIN,
         "use -IB MODE PREDICTION_SHA")
    sys.stdout.buffer.write(key(judge(*sys.argv[1:]))+b"\n")
