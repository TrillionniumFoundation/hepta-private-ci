"""Review released records with Python's standard library. Does not regenerate PCM or run ASR."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
from base64 import b64decode
import sys,json,struct,zlib
D=Path(__file__).resolve().parent

def check(ok):
    if not ok:raise ValueError('audit')

def get(f):return json.loads((D/f).read_bytes())

def h(b):return sha256(b).hexdigest()

def emit(v):return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode()

def costs(ref,hyp):
    # Backward suffix DP, then count insertions among minimum-cost alignments.
    dp={}
    for i in range(len(ref),-1,-1):
        for j in range(len(hyp),-1,-1):
            if i==len(ref):
                z=len(hyp)-j
                dp[i,j]=(z,z)
            elif j==len(hyp):dp[i,j]=(len(ref)-i,0)
            else:
                a,b=dp[i+1,j]
                c,d=dp[i,j+1]
                e,f=dp[i+1,j+1]
                dp[i,j]=min((1+a,b),(1+c,1+d),(e+(ref[i]!=hyp[j]),f))
    return dp[0,0]

def verify():
    lock=(D/'FREEZE.sha256').read_bytes()
    check(h(lock)=='fc27659cacde00a7ac2ecc3a50a6a290f8a9b11c590a419d57de0bda2c5f038a')
    for line in lock.decode().splitlines():
        digest,k=line.split('  ')
        check(h((D/k).read_bytes())==digest)
    s=get('SAV1.json')
    packet=b64decode((D/'SAV1.b64').read_text().strip(),validate=True)
    check(len(packet)==1037 and h(packet)==s['sha256'] and s['start']==6528 and s['stop']==7565)
    magic,n,m,digest=struct.unpack_from('<4sHH32s',packet)
    raw=zlib.decompress(packet[40:])
    check(magic==b'SAV1' and n+40==len(packet) and m==len(raw) and digest.hex()==h(packet[40:]))
    check(sum(x.bit_count() for x in packet)==s['bits']==4233)
    for k,v in json.loads(raw).items():
        check(k in ('candidate','status') and len(v['poles'])==27 and len(v['weights'])==11)
        check(all(len(z)==8 for z in v['poles']))
        check(sorted(map(int,v['phones']))==list(range(11) if k=='candidate' else (12,13)))
    cold=get('REPLAY.json')
    check(cold['projection_pages']==[s['clock'],s['page']] and cold['epc_source_checks']==24)
    sig=(D/'SIGNALS.json').read_bytes()
    check(h(sig)=='c544dd8980f96180fe9cd525614c8436464ce4e2fcbc4a7886b7107ba28d348b')
    rows=json.loads(sig)
    tests=('02 13 25 36 47 58 69 70 81 94 68 86 66 88 00 11 22 33 44 55 77 99 '
           '048 159 260 371 482 593 604 715 826 937 1860 2686 7042 8901').split()
    check(len(set(tests))==36 and not set(tests).intersection('17 95 24 60 38'.split()))
    vocab='zero one two three four five six seven eight nine'.split()
    line=lambda code:'wait '+' '.join(vocab[int(c)] for c in code)
    deck=list(map(line,tests))
    groups={}
    for i,(task,engine,text,stat,point) in enumerate(rows):
        duration,left,right,active,rms,digest=stat
        check(0<=left<=right<=duration<160000 and active%160==0 and active<=duration+159)
        check((engine=='silence')==(rms==0) and len(digest)==64)
        key=(task if task!='status' else 'digit' if text.startswith('wait ') else 'non_digit')+'/'+engine
        groups.setdefault(key,[]).append(i)
    lengths={'clean':7,'digit':4,'non_digit':4,'isolated':4,'cancel':1,'slow':1,
             'tight':1,'noise':1,'no_air':1}
    check(len(rows)==538 and Counter(key.split('/')[0] for key in groups)==lengths)
    expected={'digit':list(map(line,'0123456789')),'non_digit':['denied','void'],
              'isolated':vocab+['wait','denied','void'],'cancel':['void']*42}
    for k,ids in groups.items():
        check([rows[i][2] for i in ids]==expected.get(k.split('/')[0],deck))
    check(len([1 for row in rows if row[1] in ('manual','reverse')])==cold['total']==283)
    lengths={rows[i][2]:rows[i][3][0]//320 for k in ('digit/manual','clean/manual') for i in groups[k]}
    t=get('TRANSPORT.json')
    check(t['fail_closed']==17 and t['integration']['invalid_open']==51 and t['integration']['blocked_inflight'])
    check(t['exhaustive']['per_code']==[[c,lengths[line(c)]+1]for c in list('0123456789')+tests])
    check(t['exhaustive']['cuts']==4069==sum(1+n for n in lengths.values()))
    check(t['exhaustive']['void']==rows[groups['non_digit/manual'][1]][3][-1])
    xs=list('0123456789')+tests[-4:]
    for k,i in enumerate(groups['cancel/manual']):
        digits=xs[k//3]
        check(rows[i][4]==[digits,lengths[line(digits)]*(1+k%3)//4*320])
    raw_texts=get('TEXTS.json')
    tallies=get('MEASURED.json')
    check(set(raw_texts)==set(tallies)=={'vosk','wide','full'})
    clean={}
    for mode,log in raw_texts.items():
        check(len(log)==len(rows))
        rec=tallies[mode]
        check(set(groups)==set(rec['summary']))
        check(h(b''.join(emit([r[3][-1],s])for r,s in zip(rows,log)))==rec['log'])
        clean[mode]={}
        for k,ids in groups.items():
            scores=Counter()
            for i in ids:
                ref=rows[i][2].split()
                hyp=log[i].split()
                r=[x for x in ref if x in vocab]
                a=[x for x in hyp if x in vocab]
                candidate=['wait']+a==hyp and 1<=len(a)<=4
                err,ins=costs(ref,hyp)
                scores.update(dict(n=1,exact=int(ref==hyp),edits=err,tokens=len(ref),insert=ins,
                    first=int(bool(hyp) and hyp[0]==ref[0]),empty=int(not hyp),digits=int(r==a),
                    candidate=int(candidate),wrong_candidate=int(candidate and ref!=hyp)))
                if k=='cancel/manual':
                    past=[vocab[int(c)]for c in rows[i][4][0]]
                    scores.update(dict(contains_old_digit=int(any(x in past for x in a)),same_digits=int(past==a),
                                       any_digit=int(bool(a)),void_token=int('void'in hyp)))
            check(all(rec['summary'][k][a]==b for a,b in scores.items()))
            if k.startswith('clean/'):clean[mode][k.split('/')[1]]=scores['exact']
        for b,pairs in rec['pairs'].items():
            primary=groups['clean/manual']
            other=groups['clean/'+b]
            check(sum(pairs.values())==36 and pairs['both']==sum(log[i]==log[j]==ref for i,j,ref in zip(primary,other,deck)))
            check(pairs['manual_only']+pairs['both']==clean[mode]['manual'])
            check(pairs['other_only']+pairs['both']==clean[mode][b])
    return dict(decode_rows=len(raw_texts)*len(rows),pcm_rows=len(rows),withdrawals=4069,
                clean_exact=clean,reviewed_lock=h(lock),packet=h(packet))

if __name__=='__main__':print(json.dumps(verify(),sort_keys=True,indent=1))
