"""Replay the frozen q25/main on every B item using real isolated Calc and SQLite."""
import hashlib,sys,json,os,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import visible_select as v
def run(input_path,panel,folder):
    root=Path(folder)
    manifest=(root/'SHA256SUMS').read_bytes()
    v.need(hashlib.sha256(manifest).hexdigest()=='653a3529387a178bb45696bdf15f84def46d1a5707cddb04303a7c934a61b1c2')
    for name in ('sheet_calc.py','sheet_demo.py','sheet_store.py'):
        v.need((hashlib.sha256((root/name).read_bytes()).hexdigest()+'  '+name).encode()in manifest.splitlines())
    sys.path.insert(0,str(root.resolve()))
    import sheet_demo
    A,B=v.prepare(input_path,panel)
    cut=v.thresholds(A)
    source=v.corpus(input_path,v.INPUT)
    rows=[];deferred=shown=post_blank=post_display=0
    for i,ep in B:
        actions=[];last=None
        for p,(_,arms,_,_,_) in zip(v.actions(ep,cut),ep):
            y=p['q25/main']
            v.need(not y or y==arms['g6'])
            shown+=bool(y);deferred+=not y
            post_blank+=last is False and bool(y)
            post_display+=last is True and not y
            last=bool(y)
            actions.append([list(x)for x in sorted(y)])
        rows.append((source[i][0],source[i][1],actions))
    start=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='visible-select-private-')as d:
        check=sheet_demo.execute(rows,Path(d).resolve(),False,len(rows))
    v.need(check['predicted_blank_turns']==deferred and check['prediction_turns']==deferred+shown)
    v.need(sum(r['active_to_blank']for r in check['phase_receipts'][:-2])==post_display)
    return dict(base='g6',policy='q25/main',split='B',shown=shown,deferred=deferred,
        displayed_after_blank=post_blank,blank_after_display=post_display,
        private_directory_removed=not Path(d).exists(),seconds=round(time.monotonic()-start,3),calc=check)
if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(',',':')))
