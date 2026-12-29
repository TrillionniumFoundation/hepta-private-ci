"""Validate isolated native Rust logs and compare the two observed cache layouts."""
import json,hashlib,base64,zlib,re
from pathlib import Path
D=Path(__file__).resolve().parent
def need(ok,what):
    if not ok:raise ValueError(what)
def sha(b):return hashlib.sha256(b).hexdigest()
def originals():
    b=(D/'matrix.json').read_bytes()
    need(sha(b)=='62b5fbd529a1c0bc0ff949f5bcd598db24c978d7bde824b0533ae1dfc70475d2','matrix original')
    rec=zlib.decompress(base64.b64decode((D/'calls.zb64').read_bytes(),validate=True))
    need(len(rec)==51713 and sha(rec)=='1755661eeaf9c574b21d83d55712366e190143b02e80551a458014addb823c5c','native journals')
    return json.loads(b),json.loads(rec)
def eligible(log,case,skip):
    need(log.startswith('\nrunning 1 test\ntest '+case+' ... '),'selected '+case)
    positions=[l for l in log.splitlines()if l.startswith('test result: ')]
    final=positions[-1]
    need(final.startswith('test result: ok. '+('0 passed; 0 failed; 1 ignored;'if skip else '1 passed; 0 failed; 0 ignored;')),'test result '+case)
    need(log.strip().endswith(final),'terminal')
def compare(matrix,records):
    layouts=matrix['layouts']
    a,b=layouts
    need(a[0]=='A'and b[0]=='B'and a[3]=='4da0381bd957badcffaac57f64cfb4c8eacddab9'and b[3]=='a2cdb87027e8783c15747e86c45e8f3ade385b9a','version pair')
    need(matrix['mount']=='ext4' and len(set(r[4] for r in layouts))==2,'two binaries')
    bins={r[0]:r[4]for r in layouts}
    programs={}
    for arm,family in [('A','A'),('B','B'),('joint','B')]:
        obj=records[arm]
        need(sha(obj['journal'].encode())==obj['sha256'],'serialized journal')
        records0=[json.loads(x)for x in obj['journal'].splitlines()]
        n=29 if arm=='joint'else 10
        need(len(records0)==len(obj['logs'])==n and len(set(r['file']for r in records0))==n,'journal count')
        cases=[]
        for i,r in enumerate(records0):
            need(r['rc']==0 and r['sha256']==bins[family] and r['elapsed_ns']>0,'invocation')
            raw=obj['logs'][r['file']]
            need(sha(raw.encode())==r['output_sha256']and len(raw.encode())==r['bytes'],'raw bytes')
            case,*opts=r['argv']
            is_skip=arm=='joint'and i==25
            need(opts==['--exact','--nocapture','--test-threads=1']+(['--ignored']if i==26 else []),'exact invocation')
            if i in (25,26):need(case.endswith('provider_identity_survives_budget_refusal_and_consumer_process_restart'),'selector')
            eligible(raw,case,is_skip)
            if not is_skip:cases.append(case)
        need(len(cases)==len(set(cases))==(28 if arm=='joint'else 10),'unique cases')
        programs[arm]=cases
    need(programs['A']==programs['B'] and not set(programs['joint']).intersection(programs['B']),'paired coverage')
    build=records['directory']
    journal=build['calls.jsonl']['lines']
    need(sha(journal.encode())==build['calls.jsonl']['sha256'],'build journal')
    rows=[json.loads(x)for x in journal.splitlines()]
    need(len(rows)==6 and all(q['rc']==0 for q in rows),'compile, format, lint and preflight')
    for item in rows:
        if item['log']=='joint-rustfmt.log':continue
        d=build[item['log']]
        need(d['sha256']==item['sha256'] and d['bytes']==item['size'],'bound '+item['log'])
    need(rows[-1]['cmd'][-3:]==['--','-D','warnings'] and '--locked'in rows[-1]['cmd'] and '--offline'in rows[-1]['cmd'],'strict lint')
    schemas=matrix['schemas']
    need(schemas['A']==schemas['B'],'logical projection')
    x=schemas['A']
    need(x['plan']==[1440802,'19762e61dc440ee151362120fc770d40a52e9e9118b8c2661b42e53ee2fbe832'],'plan bytes')
    need(x['payload'][:2]==[896,5292847]and x['manifest'][:2]==[770,237076],'usage')
    need(x['payload'][1]+x['manifest'][1]==5529923,'logical bytes')
    seeds={};commitments=set();obs={}
    plan=['AAc','AAr','ABr','BBc','BBr','BAr']
    calls=matrix['calls']
    need(len({r['pid']for r in calls})==len(calls)==6,'six processes')
    for code,item in zip(plan,calls,strict=True):
        owner,reader,mode=code
        phase='cold' if mode=='c' else 'readback'
        need((owner,reader)==(item['writer'],item['reader'])and item['program']==bins[reader] and item['rc']==0,'case')
        need(item['file']==owner+'-'+reader+'-'+phase+'.log'and sha(item['log'].encode())==item['sha256'],'receipt')
        case,*options=item['call']
        need(case.endswith('::process41::'+phase) and options==['--exact','--ignored','--test-threads=1','--nocapture'],'fixture')
        eligible(item['log'],case,False)
        ev=re.findall(r'R41_([A-Z]+) (\{[^\n]+\})',item['log'])
        need([k for k,v in ev]==(['INPUT','COLD']if mode=='c'else ['READBACK']),'event order')
        data={k:json.loads(v)for k,v in ev}
        need(data==item['events']and all(v['pid']==item['pid']for v in data.values()),'process')
        if mode=='c':
            clock=data['COLD']
            need(clock['ok'] and clock['output'] and clock['error']is None and not clock['expired']and 0<clock['elapsed_ns']<10**10,'original deadline')
            obs[owner]=clock['elapsed_ns']
            seeds[owner]=tuple(bytes(data['INPUT'][key])for key in ('request','version','anchor'))
        else:
            seen=data['READBACK']
            need([seen[k]for k in ['funding','bytes','logical']]==[768,1440802,5529923],'readback')
            commitments.add(bytes(seen['pin']).hex())
    need(seeds['A']==seeds['B']and len(commitments)==1,'fixture agreement')
    return dict(native_selected=28,original_ignored=1,independent_selectors=10,other_build_pass=10,
        readback_calls=4,plan_protocol_pin=next(iter(commitments)),cold_ns=obs,
        production_activation=False,stage_only=b[3],prior=a[3])
if __name__=='__main__':print(json.dumps(compare(*originals()),sort_keys=True,indent=2))
