"""Post-hoc independent regex reconstruction of all hard requests, without the baseline or Rust."""
from pathlib import Path
import re,sys,json,collections,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import windows
WORD=re.compile(rb'[A-Za-z_0-9]')
NAME=re.compile(rb'[A-Za-z_][A-Za-z0-9_]{3,31}\Z')
KEY=re.compile(rb'(?<![A-Za-z0-9_])([A-Za-z_][A-Za-z0-9_]{0,31})[ \t]{0,8}[=:]([ \t]{0,8})\Z')
HARD=['copy','field','lexical','no_scope','no_cursor','wide','dictionary']

def reconstruct(data):
    fields=collections.deque(maxlen=64)
    tokens=collections.deque(maxlen=128)
    history={}
    line=0
    position=0
    key=tag=None
    counts=[[0,0]for _ in HARD]
    for t,b in enumerate(data):
        if position==t:
            match=KEY.search(data,max(0,t-64),t)
            key=None if match is None else (match[1],len(match[2]))
            tag=data[t-12:t]if t>=12 else None
        current=data[position:t]
        n=len(current)
        def past(cap=16,elapsed=1024,allow_lf=False,allow_change=False):
            if key is None or n>32:return None
            for j,(name,pad,loc,row,value)in enumerate(reversed(fields)):
                if j>=cap:break
                if name!=key[0]:continue
                if pad!=key[1] or position-loc>elapsed or (not allow_lf and row!=line):break
                if n>=len(value)or(not allow_change and not value.startswith(current)):break
                return value[n]
        def continuation():
            if key is not None or n>32:return None
            if tag is not None:
                identical=[v for loc,stamp,v in tokens if stamp==tag and loc>=position-1024]
                if len(identical)>=2 and len(set(identical))==1:
                    v=identical[0]
                    if v.startswith(current)and len(v)>n:return v[n]
            if n>=4:
                options={v[n:n+1]for loc,_,v in tokens if loc>=position-1024 and v.startswith(current)}
                if len(options)==1 and b'' not in options:return options.pop()[0]
        h,l=past(),continuation()
        if t>=8:
            last=history.get(data[t-8:t],-1025)
            dictionary=data[last] if last>=t-1024 else None
            history[data[t-8:t]]=t
        else:dictionary=None
        def both(x):return x if x is not None else l
        offers=(both(h),h,l,both(past(allow_lf=True)),both(past(allow_change=True)),both(past(64,4096)),dictionary)
        for stat,guess in zip(counts,offers,strict=True):
            if guess is not None:
                stat[0]+=1
                stat[1]+=guess!=b
        if not WORD.match(data,t):
            if 0<n<=32 and key is not None:
                fields.append((*key,position,line,current))
            if NAME.fullmatch(current):tokens.append((position,tag,current))
            position=t+1
        line+=b==10
    return dict(zip(HARD,counts,strict=True))

def main(work):
    reg,streams=windows.lock(work)
    assert reg==json.loads((D/'REGISTER.json').read_bytes())
    old=(D.parent/'joint_context_domain'/'VALUES.txt').read_bytes().splitlines()
    legacy=b''.join(b'token = '+v+b'        token = '+v+b'       \n'for v in old)
    mixed,items=streams['mixed']
    chosen=[mixed[r['source']:r['source']+r['width']]for r in items]
    report=dict(mixed_earlier=sum(mixed.find(v)<r['source']for r,v in zip(items,chosen,strict=True)),
                mixed_seen_in_legacy=sum(v in legacy for v in chosen),counts={})
    for name,seq in [('legacy',legacy),('mixed',mixed),('code',streams['code'][0])]:
        entry=json.loads((D/(name+'.json')).read_bytes())
        assert hashlib.sha256(seq).hexdigest()==entry['sequence_sha256']
        values=reconstruct(seq)
        group=entry['groups']['stream']['arms']
        for method,(used,wrong)in values.items():
            assert [used,wrong]==[group[method]['offers'],group[method]['wrong']],(name,method,used,wrong)
        report['counts'][name]=values
    print(json.dumps(report,sort_keys=True,indent=1))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    main(Path(sys.argv[1]))
