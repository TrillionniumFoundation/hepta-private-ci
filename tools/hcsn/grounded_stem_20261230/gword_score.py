"""Post-seal audit. No classifier import, network, task issue, audio or speaker output."""
from collections import Counter, defaultdict
from hashlib import file_digest, sha1, sha256
from pathlib import Path
import json
import math
import re
import sys

HERE = Path(__file__).resolve().parent
PINS = {
    "mini": (1755,61899205,"b77dc8abe5ddea0be6faf149291d4e701162fed78c7da05521e9ca7174f79265"),
    "valid": (9982,291783181,"06683ef0761319a415ee516939c64b9b7a20be0b6bb17ce8d2b6e36abe373a46"),
    "test": (4890,142673940,"6446af16af8ef28423c57aac7ec0faf091905e2580afcaca5e7733188b6ee85a"),
}
BANK = "da32f5c22c91cd9f2b65a21faeba20765c78287f1c937bc810f1d86e2dc44b72"
CUT = [296149,364287,838452,21912]
BAD = (1<<32)-1
WORDS = ("yes no up down left right on off stop go zero one two three four five six seven eight nine "
         "bed bird cat dog happy house marvin sheila tree wow backward forward follow learn visual _silence_").split()
HEADS = ["none","main","absolute","order","static"]


def need(ok, why):
    if not ok:
        raise ValueError(why)


def unique(pairs):
    d = dict(pairs)
    need(len(d) == len(pairs), "duplicate key")
    return d


def verify_rows(rows):
    index, observed = {}, {}
    order = []
    for row in rows:
        need(type(row) is list and len(row) == 5, "fields")
        a,b,p,q,k = row
        need(all(type(z) is str and re.fullmatch("[a-f0-9]{64}",z) for z in (a,b)), "digest")
        need(type(p) is int and -1 <= p <= 9, "prediction")
        need(type(q) is list and type(k) is list and len(q) == len(k) == 4 and
             all(type(x) is int and 0 <= x <= BAD for x in q) and
             (BAD not in q or q == [BAD]*4) and all(type(x) is bool for x in k) and
             k == [x <= y for x,y in zip(q,CUT,strict=True)], "Q20 mask")
        need(index.setdefault((a,b),row) == row, "inconsistent duplicate")
        need(observed.setdefault(b,(q,k)) == (q,k), "inconsistent PCM gate")
        order.append((a,b))
    need(order == sorted(order), "prediction order")
    return index,Counter(order)


def seal(pred, proof):
    raw = pred.read_bytes()
    record = proof.read_bytes()
    meta = json.loads(record,object_pairs_hook=unique)
    need(set(meta) == {"sha256","cut","bank","vm"} and type(meta["vm"]) is dict
         and meta["bank"] == BANK and meta["cut"] == CUT and
         all(type(x) is int for x in meta["cut"]) and raw.endswith(b"\n") and
         meta["sha256"] == sha256(raw).hexdigest(), "prediction binding")
    rows = json.loads(raw,object_pairs_hook=unique)
    need(set(rows) == {"rows"} and type(rows["rows"]) is list and len(rows["rows"]) == 1755, "count")
    return *verify_rows(rows["rows"]),dict(predictions=meta["sha256"],seal=sha256(record).hexdigest(),
                                          bank=BANK,cut=CUT)


def check_file(path, name):
    _,size,token = PINS[name]
    with path.open("rb") as f:
        need(path.stat().st_size == size and file_digest(f,"sha256").hexdigest() == token, "source")


def key(x,y):
    need(type(x) is bytes and type(y) is bytes and len(x) > 0 and not len(x)%2
         and len(y) == ((len(x)+3)//4)*2, "PCM lengths")
    return sha256(x).hexdigest(),sha256(y).hexdigest()


def info(r):
    path = (r.get("file") or "").replace("\\","/").strip()
    parts = path.split("/")
    name = parts[-1]
    speaker = (r.get("speaker_id") or "").strip().lower()
    m = re.fullmatch(r"([0-9a-f]{8})_nohash_(\d+)\.wav",name.lower())
    sid = m[1] if m else ""
    return path,speaker,sid,m,parts[-2] if len(parts)>1 else ""


def past(corpus,path,name):
    seen = [set() for _ in range(4)]
    counts = Counter()
    for x,y,r in corpus(path,meta=True):
        a,b = key(x,y)
        file,sid,derived,_,_ = info(r)
        counts["n"] += 1
        counts["missing_speaker"] += int(not sid)
        counts["missing_file"] += int(not file)
        counts["different_speaker"] += int(bool(sid and derived and derived != sid))
        seen[0].add(a)
        seen[1].add(b)
        if file:
            seen[2].add(file)
        seen[3].update(t for t in (sid,derived) if t)
    need(counts["n"] == PINS[name][0], "past denominator")
    counts.update(dict(groups=len(seen[3]),distinct_16=len(seen[0]),distinct_8=len(seen[1])))
    return seen,dict(counts)


def origin(speaker):
    # TensorFlow examples/speech_commands/input_data.py which_set(...,10,10).
    v = (int(sha1(speaker.encode("ascii")).hexdigest(),16) % (1<<27))*(100./((1<<27)-1))
    return "valid" if v < 10 else "test" if v < 20 else "train"


def audit(corpus,path,index,multi,old,support):
    report = Counter()
    rejected = set()
    entries = []
    by_pcm = defaultdict(list)
    files = Counter()
    labels = Counter()
    pairs = Counter()
    for x,y,r in corpus(path,meta=True):
        a,b = key(x,y)
        pairs[a,b] += 1
        need((a,b) in index, "pair missing")
        _,_,p,q,k = index[a,b]
        label = r["label"]
        need(type(label) is int and 0 <= label < 36, "label")
        labels[label] += 1
        long = len(y) > 128000
        if long:
            need(q == [BAD]*4 and p == -1, "long signal contract")
        if label == 35:
            report["long_noise"] += int(long)
            entries.append((label,"",p,k,False))
            continue
        file,s,d,m,folder = info(r)
        files[label,file] += 1
        issues = []
        if not s or not m or s != d:
            issues.append("speaker_binding")
        if not m or type(r.get("utterance_id")) is not int or int(m[2]) != r["utterance_id"]:
            issues.append("recording_binding")
        if folder in WORDS and folder != WORDS[label]:
            issues.append("directory_label")
        if d and origin(d) != "train":
            issues.append("not_training")
        if long:
            issues.append("long_word")
        if b in support:
            issues.append("support_overlap")
        for name,(raw,pcm,paths,people) in old.items():
            if a in raw:
                issues.append(name+"_16")
            if b in pcm:
                issues.append(name+"_8")
            if file in paths:
                issues.append(name+"_file")
            if s in people or d in people:
                issues.append(name+"_speaker")
        if issues:
            report.update(issues)
            rejected.update(t for t in (s,d) if t)
        i = len(entries)
        by_pcm[b].append((i,a,label,s,file,not issues))
        entries.append((label,s,p,k,False))
    need(pairs == multi and labels == Counter({j:50 if j<35 else 5 for j in range(36)}), "source counts")
    report["word_groups"] = len({s for l,s,*_ in entries if s and l<35})
    report["extra_same_8"] = sum(len(v)-1 for v in by_pcm.values())
    report["extra_same_16"] = sum(pairs.values()) - len({a for a,b in pairs})
    for v in by_pcm.values():
        if len({t[2] for t in v})>1 or len({t[3] for t in v})>1:
            report["ambiguous_8"] += len(v)
            rejected.update(t[3] for t in v if t[3])
        for _,_,l,s,f,_ in v:
            if files[l,f]>1:
                report["duplicate_file"] += 1
                if s:
                    rejected.add(s)
    report["excluded_groups"] = len(rejected)
    for v in by_pcm.values():
        i,a,l,s,f,ok = min(v,key=lambda t:(t[1],t[4]))
        if ok and s and s not in rejected:
            label,sp,p,k,_ = entries[i]
            entries[i] = (label,sp,p,k,True)
    return entries,dict(report)


def measure(rows,h):
    words = [[0,0,0] for _ in range(36)]  # correct digit, incorrect release, abstain
    blocks = [defaultdict(list),defaultdict(list)]
    for label,s,p,k,_ in rows:
        out = p if h==0 or k[h-1] else -1
        digit = 10 <= label < 20
        good = digit and out == label-10
        words[label][2 if out<0 else 0 if good else 1] += 1
        if s and label < 35:
            blocks[int(not digit)][s].append(int(good if digit else out>=0))
    def totals(indices):
        return [sum(words[j][i] for j in indices) for i in range(3)]
    def macro(block):
        vals = [sum(v)/len(v) for v in block.values()]
        return [len(vals),math.fsum(vals)/len(vals) if vals else None]
    return dict(digits=totals(range(10,20)),other=totals([j for j in range(35) if j//10!=1]),
                noise=words[35],people_correct=macro(blocks[0]),people_unsafe=macro(blocks[1]),
                words=words)


def criteria(base,trial,noise):
    C,U = base["digits"][0],base["other"][1]
    c,u = trial["digits"][0],trial["other"][1]
    n,m = sum(trial["digits"]),sum(trial["other"])
    need(c<=C and u<=U and n==sum(base["digits"]) and m==sum(base["other"]), "veto")
    coverage = all(sum(t)>=40 for t in trial["words"][:35])
    all_ten = all(t[0]>0 for t in trial["words"][10:20])
    relative = C>0 and U>0 and 2*c>=C and all_ten and u*C < c*U
    absolute = n>0 and m>0 and 5*c>=n and 10*u<=m and noise
    return dict(coverage=coverage,all_ten=all_ten,relative=relative,absolute=absolute,
                random_same_correct_expected_wrong=c*U/C if C else None,
                both=coverage and relative and absolute)


def report(rows,issues):
    full,clean,tests = {},{},{}
    eligible = [r for r in rows if r[-1]]
    for h,name in enumerate(HEADS):
        f,t = measure(rows,h),measure(eligible,h)
        full[name],clean[name] = f,t
        if h:
            tests[name] = criteria(clean["none"],t,issues["long_noise"]==5 and f["noise"]==[0,0,5])
        if h>1:
            f.pop("words")
            t.pop("words")
    return dict(full=full,clean=clean,clean_words=len(eligible),issues=issues,tests=tests,
                primary=tests["main"]["both"])


def run(mini,valid,test,audio,pred,proof):
    index,multi,binding = seal(pred,proof)
    sources = dict(mini=mini,valid=valid,test=test)
    for name,path in sources.items():
        check_file(path,name)
    sys.path.insert(0,str(HERE))
    from gword_input import corpus, training_pcm
    members = [sha256(x).hexdigest() for x in training_pcm(audio)]
    support = set(members)
    need(len(members) == len(support) == 600, "support")
    old,prior = {},{}
    for name,path in (("valid",valid),("test",test)):
        old[name],prior[name] = past(corpus,path,name)
    entries,issues = audit(corpus,mini,index,multi,old,support)
    for name,path in sources.items():
        check_file(path,name)
    return dict(schema="gword.score.v1",binding=binding,old=prior,
                **report(entries,issues))


if __name__ == "__main__":
    try:
        print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,
                         separators=(",",":"),allow_nan=False))
    except Exception as e:
        raise SystemExit("gword score refused: "+type(e).__name__) from None
