"""Desktop CPU trial using isolated blank workbooks and private SQLite state.
No user files, accounts or device actions. Leave only synthetic documents and receipts.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from document_app import *
def checkpoint(p):
    result=subprocess.check_output([sys.executable,'-I','-B',str(ROOT/'document_verify.py'),str(p)],text=True,timeout=15)
    return json.loads(result)
def present(directory,bundle):
    directory.mkdir()
    for f,b in unpack(bundle).items():
        with (directory/f).open('xb')as h:h.write(b)
def office_check(dest):
    with tempfile.TemporaryDirectory(dir=dest)as t:
        env=dict(os.environ,HOME=t,XDG_CONFIG_HOME=t,TMPDIR=t)
        env['SAL_USE_VCLPLUGIN']='svp'
        app=['soffice','--headless','--norestore','--nodefault','-env:UserInstallation='+(Path(t)/'ui').as_uri()]
        result={}
        for name in ('cards.docx','cards.xlsx','cards.html'):
            target=dest/('proof_'+name.split('.')[1])
            target.mkdir()
            try:
                start=time.monotonic_ns()
                r=subprocess.run([*app,'--convert-to','pdf','--outdir',str(target),str(dest/name)],cwd=t,env=env,capture_output=True,timeout=45)
                stop=time.monotonic_ns()
                f=target/'cards.pdf'
                entry=dict(elapsed_us=(stop-start)//1000,produced=not r.returncode and f.is_file())
                if entry['produced']:
                    string=subprocess.check_output(['pdftotext','-layout',str(f),'-'],text=True,timeout=15)
                    hits=len(re.findall(r'P\d\d\b',string))
                    values=re.findall(r'(P\d\d)\s+(Azure|Jade|Rose|Sand)\s+(\d+)\s+(\d+)\s+(\d+)',string)
                    fmt=FILES.index(name)
                    checks=0
                    for n,row in enumerate(values):
                        group,slot=divmod(n,4)
                        i=1+((4*group+fmt)*5+slot*3)%16
                        factor=(12,4,8,1)[group];packs=7+2*i
                        checks+=row==(f'P{i:02}',DESK[group],str(packs),str(factor),str(packs*factor))
                    entry.update(bytes=f.stat().st_size,text_row_ids=hits,readable_rows=len(values),verified_rows=checks,sha256=digest(f.read_bytes()))
                result[name]=entry
            except (OSError,subprocess.SubprocessError)as e:
                result[name]=dict(failure=type(e).__name__)
    return result
def run(deps,dest):
    start=time.monotonic_ns()
    need=(ROOT/'dual.hepta').read_text()
    assert need==program()
    p=dest/'local.sqlite'
    values=data(dest)
    with tempfile.TemporaryDirectory(dir=dest)as td:
        temp=Path(td)
        core=build(need,'dual',deps,temp)
        router=build((ROOT/'route.hepta').read_text(),'route',deps,temp)
        kernel=function(temp/'dual.so','dual');fn=function(temp/'route.so','route')
        mem=Dual(maps(1024),kernel)
        boot=time.monotonic_ns()
        empty=blanks();init(p,empty)
        snapshots=[checkpoint(p)]
        failures=refusals(mem,fn,values)
        paid=[];history=[];policy=PRIOR
        # A single private, explicit desk-specific feedback case, absent from every task.
        corrected=patch(PRIOR,'Azure',5,60,True)
        assert sum(a!=b for a,b in zip(PRIOR,corrected))==1
        assert 5 not in values
        for task,weight in [('parent',PRIOR),('edited',corrected)]:
            t0=time.monotonic_ns()
            rows,note=infer(mem,fn,values,weight)
            elapsed=(time.monotonic_ns()-t0)//1000
            assert note['admitted']==64
            payload=render(empty,rows)
            g,previous,_,_=read(p)
            before=time.monotonic_ns()
            for stale,ok in [(True,True),(False,False)]:
                try:commit(p,g-int(stale),previous,payload,weight,ok)
                except ValueError:failures+=1
                else:raise AssertionError('must refuse')
                assert read(p)[:2]==(g,previous)
            pin=commit(p,g,previous,payload,weight,True)
            try:commit(p,g,previous,payload,weight,True)
            except ValueError:failures+=1
            else:raise AssertionError('replay')
            assert read(p)[:2]==(g+1,pin)
            state=checkpoint(p);snapshots.append(state)
            present(dest/task,read(p)[2])
            paid.append(dict(generation=g+1,model_us=elapsed,end_to_end_us=(time.monotonic_ns()-t0)//1000,**note))
            history.append((payload,weight))
        assert [v['hits']for v in snapshots[1:]]==[48,64]
        controls={}
        for mode in ('no_long','no_short','reset'):
            _,controls[mode]=infer(mem,fn,values,corrected,mode)
            assert controls[mode]['refused']==64
        # Four rows of a counterfactual second package size share exactly the same decision input.
        # Firm order data would need an additional discriminator. Never alter receipts or select rows.
        alternative=sum(row[4]==str(int(row[2])*6)for grid in rows for row in grid[:4])
        assert alternative==0
        for blob,w in [history[0],(empty,PRIOR)]:
            g,previous,_,_=read(p)
            commit(p,g,previous,blob,w,True)
            snapshots.append(checkpoint(p))
        assert snapshots[3]['blob']==snapshots[1]['blob']and snapshots[4]['blob']==snapshots[0]['blob']
        assert snapshots[3]['commit']!=snapshots[1]['commit']
        assert read(p)[2]==empty
        # Only synthetic demonstrator exports remain outside the reverted versioned scope.
        before_office=time.monotonic_ns()
        rendered=office_check(dest/'edited')
        end=time.monotonic_ns()
        return dict(sandbox='private synthetic local only',core=core,router=router,initial=PRIOR,edited=corrected,
              build_us=(boot-start)//1000,application_us=(before_office-boot)//1000,
              total_with_external_render_us=(end-start)//1000,stages=snapshots,timing=paid,controls=controls,
              rejected=failures,office=rendered,counterexample=dict(same_features_alternate_size=6,initial_hits=16,edited_hits=alternative,maximum_if_both_scored=16,denominator=32),
              blank_restored=True,previous_manifest_replay_resisted=False,all_quantities_synthetic=True)
if __name__=='__main__':
    os.umask(0o077);assert __debug__
    where=Path(tempfile.mkdtemp(dir=ROOT,prefix='desk-'));print(where,flush=True)
    output=run(Path(sys.argv[1]).resolve(),where)
    f=where/'receipt.json';f.write_text(json.dumps(output,indent=1,sort_keys=True))
    print(digest(f.read_bytes()),output['office'])
