"""Repeat all 23 original controls without changing their interpreter."""
from registry import HOME,CROSS,Path,verify,stream,load,save,sha,check,ARMS,argparse
from receiver import Receiver,METHODS
from selection import sources


def run(path,out):
    verify()
    engine=Receiver(None)
    original=load(CROSS/'report.json')
    check(original['identity']==engine.identity,'original weights')
    report=dict(seal=sha(HOME/'FREEZE.sha256'),identity=engine.identity,repos={})
    for repo in ARMS:
        engine.reset_repository()
        for name,(r,x) in sources(CROSS/'data',repo):
            record,_=engine.replay(r,x)
            check(record==original['repos'][repo]['files'][name],'warm-up')
        print(repo,'warm',engine.editor.files,flush=True)
        files={}
        for name,(r,x) in stream(path,repo):
            files[name],_=engine.replay(r,x)
            if len(files)%32==0:
                print(repo,len(files),flush=True)
        report['repos'][repo]=files
    save(out,report)


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('out',type=Path)
    a.add_argument('--data',type=Path,default=HOME/'data')
    args=a.parse_args()
    run(args.data,args.out)
