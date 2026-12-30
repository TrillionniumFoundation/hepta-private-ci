"""Independent audit of assessor-free, order-invariant cache. Python 3.12 stdlib."""
from pathlib import Path
from hashlib import sha256
import collections,json,sys,os,re,itertools
LOCK=dict(cache='8fb9c301674d47604a73172224ae71f6bbd1b2cbd323aaf352d3638a4dc85c8b',
          metadata='36c3a89e8d3c32a7ed0dde2fac1c0c88d6b5c30124903860ffe27ad8180dd421',
          program='8645ae261b5e3b088b866be8c695b203dbf12b41c92d386f0915c0e5aceecab2',
          forward='dbb34ec74f87795b2ede08cbf3458556860261acf18dcbc390869115dd18f9e0',
          cache_code='9c81b16478cd47849ef63e6b9db6f2c58bd0aa069bdff23c57b3936494161cde',
          score='da488b082d84fc0a32b85a778036814e6b6e4a7920150d737db23aba6ede2dd0')
def h(b):return sha256(b).hexdigest()
def raw(p,pin):
    b=p.read_bytes()
    if h(b)!=pin:raise ValueError('input lock')
    return b
def independent(pages,predictions):
    if len(pages)!=len(set(pages))or len(pages)!=len(predictions):raise ValueError('not bijective')
    d={q:sha256(q).digest()+sha256(p).digest()for q,p in zip(pages,predictions)}
    state=sha256()
    for q in sorted(d):state.update(d[q])
    return state.hexdigest()
def verify(source,inputs,root):
    assert __debug__ and sys.dont_write_bytecode
    meta=json.loads(raw(source/'cache_identity.json',LOCK['metadata']))
    note=json.loads(raw(root/'cache.json',LOCK['cache']))
    declared=json.loads(raw(source/'openpi_program.json',LOCK['program']))
    for k,v in declared.items():raw(source/k,v)
    raw(source/'openpi_cache.py',LOCK['cache_code'])
    raw(source/'openpi_score.py',LOCK['score'])
    assert note['unscored']is True and note['program']==LOCK['forward']==declared['openpi_forward.py']
    sys.path.insert(0,str(source))
    from openpi_forward import load,calc,ARMS,checked
    from openpi_grid import spans,dump
    from openpi_score import read,shape
    assert checked()==LOCK['forward']
    # Cache bytes loaded in advance. The per-page model receives only sentence lists.
    material={}
    for split in ('test','dev'):
        pages=raw(inputs/split/'input.jsonl',meta[split]['sha256']).splitlines(keepends=True)
        assert len(pages)==meta[split]['pages']==len(set(pages))
        assert all(line.endswith(b'\n') and dump(read(line))==line and set(read(line))=={'sentence_texts','participants'}for line in pages)
        assert h(b''.join(sorted(pages)))==meta[split]['set_sha256']==note[split]['inputs']
        files={f.stem:f.read_bytes().splitlines(keepends=True)for f in (root/split).glob('*.jsonl')}
        assert set(ARMS)==set(files)==set(note[split]['associations'])
        material[split]=pages,files
    assert set(material['dev'][0]).isdisjoint(material['test'][0])
    # Audit our local Python process's read footprint. Only the precommitted numeric weights
    # should be opened by forward.load(). No network, external processes or inherited state.
    access=[];perpage=[]
    def observe(event,args):
        if event=='open':access.append(str(args[0]))
        if event.startswith('socket.')or event.startswith('subprocess.'):perpage.append(event)
    sys.addaudithook(observe)
    bank=load()
    assert access==[str(source/'openpi_ports.json')]
    access.clear()
    results={}
    for split,(lines,answers)in material.items():
        steps=0;changed=0;prefix_states=0;swaps=0;roll=0
        rates={a:collections.Counter()for a in ARMS}
        for arm,out in answers.items():
            base=independent(lines,out)
            assert base==note[split]['associations'][arm]
            assert independent(lines[::-1],out[::-1])==base
            roll+=1
            for i,j in itertools.combinations(range(len(lines)),2):
                if out[i]==out[j]:continue
                test=out.copy();test[i],test[j]=out[j],out[i]
                assert independent(lines,test)!=base
                swaps+=1
        try:independent([lines[0]]*2,answers[ARMS[0]][:2])
        except ValueError:pass
        else:raise AssertionError('duplicates')
        for i in reversed(range(len(lines))):
            row=read(lines[i]);ss=row['sentence_texts'];ids=spans(ss)
            assert row['participants']==list(ids)
            steps+=len(ss)
            for a in reversed(ARMS):
                line=answers[a][i]
                output=read(line);shape(row,list(ids.values()),output,True)
                assert dump(output)==line
                for t in reversed(range(1,len(ss)+1)):
                    sub=ss[:t]
                    produced,occurrences=calc(sub,a,bank)
                    count=len(spans(sub))
                    assert produced['events']==output['events'][:t]
                    assert produced['rank']==[r[:t]for r in output['rank'][:count]]
                    assert produced['state']==[r[:t+1]for r in output['state'][:count]]
                    prefix_states+=count
                    if t==len(ss):
                        assert dump(produced)==line
                        for (k,_),n in occurrences.items():rates[a][k]+=n
                    changed+=1
        assert changed==note[split]['checks']and steps==meta[split]['steps']
        assert all(v==collections.Counter(note[split]['costs'][a])for a,v in rates.items())
        results[split]=dict(pages=len(lines),steps=steps,arms=len(answers),ordered_associations=len(lines)*len(answers),
            prefix_forward_checks=changed,prefix_visible_slot_checks=prefix_states,
            paired_reversals=roll,single_arm_different_row_swap_rejections=swaps,
            equal_arms=[[a,b]for a,b in itertools.combinations(ARMS,2) if answers[a]==answers[b]])
    assert not access and not perpage
    return dict(locked=LOCK,read_by_load=['openpi_ports.json'],forward_file_opens=len(access),
        network_or_subprocess_events=len(perpage),prior_program='c9b6658cd5870a0f24de5071df420cd69fea09b9',
        cache_commit='bfa778c9284ae29063e1ee32752b4f36fc678592',forward_order='reverse panels, pages, arms, prefixes',
        scores=False,independent_associations=True,observations=results)
if __name__=='__main__':print(json.dumps(verify(*(Path(x).resolve()for x in sys.argv[1:])),sort_keys=True))
