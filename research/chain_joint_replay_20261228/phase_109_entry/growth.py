"""Local PGH2 default wall vs retained logical input, fresh private development stores only."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from collect import B,C,CLI,D,ENV,Q,R,T,TREE,U,SOURCE_FILES,bundle,cmd,dump,json,mark,need,obj,save,sha,shutil,sp,stamp,tempfile
import hashlib
ARCH='evidence/pon-native-fullpath-20261108-a1a69c624/processes'
S=R/'step101/release/source'
STAGED='462ddedf6eb777970deb30fafd17c36f751a774f'
FILES={'context.stdout.json':'c90f8ef5b23b4e3000d346d8b4cf85015253efb607c973acd0c04909dfd3e80f',
       'gate-readback.json':'9bb3910620f18a954c652ad78be0b4213c04fc970a190cd6df585f120e053ec7',
       'candidate.pnp2':'a98b792fd1b87d8227149c70e6ca7a87eba27b9e5f2bbd014098a5aaf3e4d22c'}
def git(t,b):
 return hashlib.sha1(f"{t} {len(b)}\0".encode()+b).digest()
def tree(d):
 def entry(k):
  v=d[k]
  mode,h=('40000',tree(v)) if isinstance(v,dict) else v
  return mode.encode()+b" "+k+b"\0"+h
 return git('tree',b''.join(entry(k) for k in sorted(d,key=lambda s:s+b'/' if isinstance(d[s],dict) else s)))
def index(root):
 data=sp.check_output(['git','--no-optional-locks','ls-files','--stage','-z'],cwd=root)
 out={}
 for row in data.rstrip(b'\0').split(b'\0'):
  index,name=row.split(b'\t',1); mode,oid,stage=index.split();d=out;pieces=name.split(b'/')
  if stage!=b'0':raise ValueError(name)
  for k in pieces[:-1]:d=d.setdefault(k,{})
  d[pieces[-1]]=(mode.decode(),bytes.fromhex(oid.decode()))
 return out

def gather(d):
    need(shutil.disk_usage(D).free>=54*2**30,'disk guard')
    pf=cmd('bash','scripts/project-preflight.sh','--dev')
    need(json.loads(pf)['packages']==26 and json.loads(pf)['result']=='PASS','preflight')
    need(cmd('git','rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[C,TREE],'revision')
    need(sha(B.read_bytes())==CLI,'CLI')
    si=index(S)
    need(tree(si).hex()==STAGED,'staged source tree, informational only')
    native=json.loads(obj(Q))['source_sha256']
    other=json.loads((S/Q).read_bytes())['source_sha256']
    need(len(native)==23 and native.keys()==other.keys(),'register')
    keys=sorted(set(native)|set(SOURCE_FILES)|{'RELEASE_READINESS.md','formal/pon-nakamoto-v1/NATIVE_FORK_MAPPING_V1.md',T+'/examples/native_fullpath_v1.rs'})
    lines={}
    for f in keys:
        orig=obj(f);cmp=(S/f).read_bytes();entry=si
        for name in f.split('/'):entry=entry[name.encode()]
        need(mark(cmp)['blob']==entry[1].hex() and (U/f).read_bytes()==orig,'checked files '+f)
        if f in native:need(sha(orig)==native[f] and sha(cmp)==other[f],'registered '+f)
        lines[f]={'source':mark(orig),'other':mark(cmp),'registered':f in native}
    save(d,'compare.json',dump(dict(commit=C,tree=TREE,other_staged_only=STAGED,collector=sha(Path(__file__).read_bytes()),preflight=sha(pf),
             binary=CLI,archive=ARCH,files=lines)))
    save(d,'other-register.json',(S/Q).read_bytes())
    for f,h in FILES.items():
        b=obj(ARCH+'/'+f);need(sha(b)==h,'fixture '+f)
        save(d,'growth/'+f,b)
    ctx=json.loads((d/'growth/context.stdout.json').read_bytes())
    g=json.loads((d/'growth/gate-readback.json').read_bytes())['attempts'][0]
    need(g['id']=='valid' and g['status']=='accepted','original accepted')
    return ctx,g['block_hex'],(d/'growth/candidate.pnp2').read_bytes()
def execute(d,ctx,block,packet):
    with tempfile.TemporaryDirectory(dir=d)as w:
        root=Path(w);env=dict(PATH='/usr/bin:/bin',LANG='C',LC_ALL='C',TMPDIR=w)
        i=0
        for mode in ['wall','logical']:
            for action in ['status','submit','packet-status','recover','export','status']:
                i+=1
                args=['growth-'+action,'--development','--store',mode,'--growth-namespace',ctx['namespace'],'--genesis-time',str(ctx['genesis_time'])]
                inp=b''
                if action in ('submit','packet-status'):
                    args+=['--packet-stdin'];inp=packet
                if mode=='logical' and action=='submit':args+=['--logical-now',str(ctx['logical_now'])]
                if action=='export':args+=['--block',block,'--output',mode+'.out']
                pre=stamp()
                proc=sp.Popen([B,*args],stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE,cwd=root,env=env)
                out,err=proc.communicate(inp,timeout=60);post=stamp()
                need(b'/home/'not in out+err,'unexpected host path')
                save(d,f'growth/{i:02}.out',out)
                if err:save(d,f'growth/{i:02}.err',err)
                row=dict(i=i,argv=args,before=pre,after=post,pid=proc.pid,exit=proc.returncode,stdout=sha(out),stderr=sha(err),stdin=sha(inp))
                with (d/'growth/records.jsonl').open('ab')as f:f.write(dump(row))
                need(not err and proc.returncode==0,'operation '+str(i)+' '+err.decode()[:120])
                j=json.loads(out)['result']
                if action=='status':
                    need(all(j[k]==ctx[k+'_hex']for k in ('genesis','network','parameters')),'config')
                if action=='submit':need(j['active']==j['block']==block and j['admitted'],'successful growth')
                if action=='export':
                    value=(root/(mode+'.out')).read_bytes()
                    need(value==packet,'packet bytes')
                    save(d,'growth/'+mode+'.pnp2',value)
        need(sha(B.read_bytes())==CLI,'unchanged ELF')
        print('GROWTH_CALLS',i,flush=True)
if __name__=='__main__':
    label=sys.argv[1]
    need(label.isascii()and label.isalnum(),'new label')
    d=D/label;d.mkdir(mode=0o700)
    execute(d,*gather(d))
    bundle(d,'growth',lambda p:True)
