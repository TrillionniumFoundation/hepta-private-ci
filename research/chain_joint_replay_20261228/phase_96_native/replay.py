"""Offline replay of the 14 selected Linux tests from the fixed feature build."""
from pathlib import Path
import hashlib,json,re,subprocess,sys,tempfile
D=Path(__file__).resolve().parent
def check(cond,label):
    if not cond:raise ValueError(label)
def pin(b):return hashlib.sha256(b).hexdigest()
def main():
    data=(D/'physical.json').read_bytes()
    check(pin(data)=='ded246c8fafb90e3643821f226df4295a797ed91d31389dc5d14a03fe168bada','physical projection')
    x=json.loads(data)
    roster=x['harness']
    check(sum(t['bytes']for t in roster.values())==x['harness_bytes']==2780842496,'roster size')
    check(len(roster)==389 and x['selector_tests_run_by_this_program']==0 and not x['production_activation'],'physical scope')
    phases=x['phases']
    check([phases[l]['workspace_artifacts']for l in ('check','build','tests')]==[504,37,503],'projections')
    calls=json.loads((D/'calls.json').read_bytes())
    check(len(calls)==34,'call records')
    with tempfile.TemporaryDirectory()as d:
        root=Path(d)
        for p,t in calls.items():
            check(re.fullmatch(r'native-(more|core)/[A-Za-z0-9_-]+\.(log|jsonl|json)',p) and isinstance(t,str),'portable text record')
            f=root/p
            f.parent.mkdir(exist_ok=True)
            with f.open('xb')as h:h.write(t.encode())
        chosen=set()
        for group,n in [('core',5),('more',9)]:
            sub=root/('native-'+group)
            rows=[json.loads(b)for b in (sub/'records.jsonl').read_bytes().splitlines()]
            check(set(q.name for q in sub.iterdir())=={k+'.log' for k,_ in rows}|{'end.json','records.jsonl'},'all outputs')
            for mode in ('-IB','-IBO'):
                raw=subprocess.check_output([sys.executable,mode,str(D/'cases.py'),'--physical',str(D/'physical.json'),'--replay',str(sub),'--group',group],cwd=root)
                check(raw==(D/(group+'.log')).read_bytes(),'original projection')
            e=json.loads(raw)
            check(e['passed']==n and len(e['labels'])==n and e['inherited']==0 and not e['production_activation'],'group')
            check(e['explicitly_ignored_run']==int(group=='core'),'explicit opt-in')
            check(not chosen.intersection(e['labels']),'unique labels')
            chosen.update(e['labels'])
            print(group,len(rows),len(e['labels']),e['records_sha256'])
    check(len(chosen)==14,'selectors')
    print('PASS',x['commit'],len(roster),len(chosen))
if __name__=='__main__':main()
