"""Read every file in two Git trees and reconcile the intermediate census."""
import hashlib,json,sys,re
from pathlib import Path
from scan import PIN,EXPECTED,scan,entries
P=Path(__file__).resolve().parent
MID='49e03578744493a18240091854d0ad0bcf7456f8c23646fd8eaeef6c779295e1'


def need(x,label):
    if not x:raise ValueError(label)


def main(path,folder):
    updates=json.loads((P/'DELTA.json').read_bytes())
    changed={p:(h,s) for p,h,s in updates['files']}
    need(updates['base']==PIN and len(changed)==len(updates['files'])==195,'delta')
    need(sum(s=='modified' for h,s in changed.values())==3 and
         sum(s=='added' for h,s in changed.values())==192,'types')
    old=[]
    focal=set()
    edited=[]
    def stream():
        paths=set()
        for p,b in entries(path):
            need(p not in paths,'unique old')
            paths.add(p)
            old.append('%s\t%d\t%s\n'%(hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest(),len(b),p))
            if p in changed:
                need(changed[p][1]=='modified','original')
            else:
                if 'hcsn' in p.lower() or (b'\0' not in b and b'hcsn' in b.lower()):focal.add(p)
                yield p,b
        need(hashlib.sha256(''.join(sorted(old)).encode()).hexdigest()==EXPECTED,'first listing')
        for p,(h,s) in sorted(changed.items()):
            need((p in paths)==(s=='modified'),'status')
            file=folder/p
            need(folder.resolve() in file.resolve().parents and not file.is_symlink(),'regular')
            b=file.read_bytes()
            need(hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==h,'supplement')
            if 'hcsn' in p.lower() or (b'\0' not in b and b'hcsn' in b.lower()):focal.add(p)
            edited.append('%s\t%d\t%s\n'%(h,len(b),p))
            yield p,b
    new=scan(stream())
    middle=[x for x in old if x.strip().split('\t')[2] not in changed]
    middle.extend(x for x in edited if not x.split('\t')[2].startswith('research/ndu_portfolio_continuation_20261229/'))
    need(hashlib.sha256(''.join(sorted(middle)).encode()).hexdigest()==MID,'second listing')
    need(new['paths']==23917 and new['rs_paths']==6663 and new['problem'] is None,'latest')
    new.update(pin=updates['tip'],first_listing=EXPECTED,intermediate_listing=MID,
               intermediate_commit='9198f5afa9c35bb820e5c515b35ebae1a8277c2a',
               focal_paths=len(focal),named_focal=sum('hcsn' in p.lower() for p in focal),
               other_focal=sorted(p for p in focal if 'hcsn' not in p.lower()),
               supplement_bytes=sum(int(x.split('\t')[1]) for x in edited))
    del new['match']
    return new


if __name__=='__main__':
    print(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,ensure_ascii=False,sort_keys=True))
