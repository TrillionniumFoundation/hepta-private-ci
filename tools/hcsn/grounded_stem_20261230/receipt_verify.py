"""Independent accounting of the frozen six-field trial, with no speech synthesis required."""
from pathlib import Path
import json,hashlib,copy
from booking_desk_gate import require,decode,proposal
HERE=Path(__file__).resolve().parent

def verify(obj):
    for s in (HERE/'receipt_frozen.sha256').read_text().splitlines():
        pin,k=s.split()
        require(hashlib.sha256((HERE/k).read_bytes()).hexdigest()==pin,'input changed')
    def count(truth,out):
        def verdict(pairs):
            c=w=r=0
            for a,b in pairs:
                if a==b:
                    c+=1
                elif '?' in b:
                    r+=1
                else:
                    w+=1
            return dict(correct=c,wrong=w,reject=r)
        rows=list(zip(truth,out,strict=True))
        cells=[v for a,b in rows for v in zip(a,b,strict=True)]
        bad=sum(len(x)!=len(y) or any(v!='?' and v!=u for u,v in zip(x,y)) for x,y in cells)
        return dict(row=verdict([(' '.join(a),' '.join(b)) for a,b in rows]),
                    field=verdict(cells),wrong_symbols_including_partial=bad)
    for case,src,ids in [('synthetic','booking_desk_proposals',list(range(4))),
                         ('next','booking_next_memory',json.loads((HERE/'booking_next_desk_check.json').read_bytes())['saved'])]:
        require(len(ids)==(4 if case=='synthetic' else 10),'source denominator')
        rows=(HERE/(src+'.jsonl')).read_bytes().splitlines()
        expected=[]
        for j in ids:
            err,slot=proposal(decode(rows[j]))
            require(err is None,'model source')
            expected.append(['D%03d'%j]+['-' if slot[k] is None else str(slot[k])
                for k in ('date','time','people','rooms','nights')])
        trial=obj[case]
        require(trial['expected']==expected,'no replacement')
        require(set(trial['records'])==set(trial['summary'])=={'ink2','ink4','ink6','ocr4'},'arms')
        for name,rec in trial['records'].items():
            require(count(expected,rec)==trial['summary'][name],'visual accounting')
    def packet(r):
        tx,date,time,*counts=r
        return [tx[1:],date[0:2]+date[-2:],'00000' if time=='-' else '1'+time[:2]+time[3:]]+[
                '000' if c=='-' else str(100+int(c)) for c in counts]
    gold=list(map(packet,expected))
    require(gold==obj['packets'] and all(len(''.join(v))==21 for v in gold),'packets')
    a=obj['audio']
    require(set(a)=={'awb','kal','kal16'},'voices')
    pcms=[]
    for v in a.values():
        s=v['symbols']
        require(len(s)==26 and set(s)<=set('0123456789?') and len(v['pcm_sha256'])==26,'range')
        pcms+=v['pcm_sha256']
        require(sum(s[j]==str(j) for j in range(10))==v['digit_hits']
            and s[:10].count('?')==v['digit_omits'] and s[10:18].count('?')+v['negative_accepts']==8
            and s[18:].count('?')+v['unrelated_accepts']==8,'word counting')
        pred=[[x.translate(str.maketrans('0123456789',s[:10])) for x in row] for row in gold]
        require(v['records']==pred and v['summary']==count(gold,pred),'packet accounting')
    require(len(set(pcms))==78,'PCM duplicated')
    return dict(unique_pcm=len(set(pcms)),rows=10,words_per_row=21,release=False,
                projections_only=True,letters_not_scored=['domain','venue'])

if __name__=='__main__':
    data=(HERE/'receipt_first.json').read_bytes()
    require(hashlib.sha256(data).hexdigest()=='d04a513fe2f4d3d096410995808e4510387dd2a42f7f98762795e4c7468276fe','first result')
    x=json.loads(data)
    report=verify(x)
    bad=[]
    for path in ('next/records/ink4','next/summary/ocr4/row','synthetic/expected',
            'audio/awb/symbols','audio/kal/records','audio/kal16/digit_hits','packets','audio/awb/pcm_sha256'):
        y=copy.deepcopy(x)
        row=y
        *keys,last=path.split('/')
        for k in keys:
            row=row[k]
        row[last]=row[last][1:] if type(row[last]) in (list,str) else {}
        try:
            verify(y)
        except (ValueError,IndexError,TypeError,KeyError):
            bad.append(path)
        else:
            raise RuntimeError(path)
    print(json.dumps(dict(report,mutations=bad),sort_keys=True))
