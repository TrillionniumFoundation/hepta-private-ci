"""Reconstruct every stored aggregate from the raw receipts with the HIA interpreter.
Does not repeat Qt, compiled Rust or clock measurements. No native object required here.
"""
from pathlib import Path
import json,sys,os,subprocess,tempfile
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_app_audit as audit
from av_app_cases import compact,pin
from av_app_reference import need
import av_app_cases as env


def main(src):
    os.environ['AV_PERIOD_DEPS']=str(src)
    contents=ROOT/'av_app_manifest.json'
    if contents.is_file():
        for key,identity in json.loads(contents.read_bytes()).items():
            need(sha256((ROOT/key).read_bytes()).hexdigest()==identity,key)
    pins=json.loads((ROOT/'av_app_inputs.json').read_bytes())
    for n,digest in pins['programs'].items():
        need(sha256((ROOT/n).read_bytes()).hexdigest()==digest,'pretest '+n)
    record_path=ROOT/'av_app_receipt.json'
    report=json.loads(record_path.read_bytes())
    ref=audit.report(src)
    from av_app_rank import copy_test,PosteriorSelector,g
    engine=g.IntegerCheck()
    words=[]
    for k,mode in env.names():
        initial,_=env.schedule(k,mode)
        model=PosteriorSelector(initial,mode,engine=engine)
        words.append([copy_test(model)[1]])
    with tempfile.TemporaryDirectory() as tmp:
        t=0
        for j in range(4):
            for payload in json.loads((ROOT/f'av_app_raw_{j}.json').read_bytes()):
                (Path(tmp)/f'round_{t:02d}.json').write_bytes(compact(payload))
                for i,item in enumerate(payload['record']['states']['posterior']):
                    s=PosteriorSelector.restore(item['checkpoint'],engine,item['token'])
                    restored,w=copy_test(s)
                    need(restored.round==t+1,'epoch')
                    words[i].append(w)
                t+=1
        need(t==64,'raw epochs')
        fresh=audit.inspect(src,Path(tmp),ref)
    fresh['checkpoint_digests']=[sha256(b''.join(w.to_bytes(8,'big',signed=True)
           for w in history)).hexdigest() for history in words]
    fresh['native_row_witness']=pin(json.loads((ROOT/'av_app_row.json').read_bytes()))
    need(compact(fresh)==compact(report),'materialized receipts')
    hashes={}
    for stem,target,extra in [
        ('row','row',False),('fold','fold',False),('rank','rank',False),
        ('rank','rank_observed',True),('margin','margin',True)]:
        argv=[sys.executable,'-I','-B',str(ROOT/f'av_app_{stem}.py'),str(src)]
        if extra:argv.append(str(record_path))
        output=subprocess.check_output(argv,cwd=ROOT,timeout=150)
        need(output==(ROOT/f'av_app_{target}.json').read_bytes(),'replay '+target)
        hashes[target]=sha256(output).hexdigest()
    return dict(batches=t,checks=hashes,query_criterion=report['criterion'],
                receipt_sha256=sha256(record_path.read_bytes()).hexdigest(),application_reexecuted=False)


if __name__=='__main__':print(json.dumps(main(Path(sys.argv[1]).resolve()),indent=1,sort_keys=True))
