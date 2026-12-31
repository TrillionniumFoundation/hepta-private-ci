"""Fulltext census for the pinned public branch trees. Run walk.py first, reuse its bare directory."""
from pathlib import Path
import sys,json,os,re,hashlib,subprocess
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import walk
from index import consume,unpack
from walk import git,disk,ensure

import tempfile
from collections import Counter
TOPICS={
  'event': r'event.driven|event.flow|continuous.time|renewal|point.process|事件驱动|连续时间|更新过程|更新核|半群',
  'distribution': r'first.passage|first.hit|first.arrival|moving.boundary|free.boundary|首达|首次到达|自由边界|移动边界|有限体积',
  'direct': r'weight.space.program|direct.{0,18}(weight|assign|edit)|weight.edit|closed.form|直接.{0,6}(写入|填权|赋权|编辑)|权重编辑|解析赋值|闭式解',
  'hidden': r'hidden.(target|layer|edit|write)|internal.(write|edit)|隐层|隐藏层|隐目标|内部权重|中间层',
  'retention': r'anchor|retention|protected.subspace|non.regression|no.forgetting|保护域|锚点|无遗忘|保持率|回退',
  'theta': r'theta.memory|theta.theory|theta.clock|θ.{0,3}(时钟|核|模态|记忆)|正谱|谱记忆',
  'field': r'parameter.field|observable.readout|\bPFT\b|参数场',
  'hia': r'\bHIA\b|hia[-_](direct|agent|kernel|program)|\.hepta\b|Q24|Q48',
  'neuron_cell': r'hepta.(neuron|cell)|shared.encoder|cell.construction|cell.split|细胞分[裂化]|共享编码器|干细胞',
  'user_effect': r'android|desktop|accessibility|user.feedback|real.user|host.effect|桌面|手机|真实用户|实际用户',
  'multimodal': r'multi.?modal|audio.visual|cross.modal|全模态|多模态|视听|跨模态',
  'transfer': r'out.of.(domain|distribution)|held.out|holdout|external.transfer|留出|跨域|跨任务|跨来源|域外',
  'control': r'transformer|attention|\bSDPA\b|\bGRU\b|ridge|岭回归|自注意力',
  'rsi': r'\bRSI\b|recursive.self|self.edit|self.improv|递归自|自编辑|自我编辑|自我改进|改进器',
  'large': r'\b(billion|[01](\.[15])?B)\b|十亿|一亿|亿参|五亿',
}

TOPICS.update({
    'spike':r'spik(e|ing)|integrate.and.fire|\blif\b|脉冲|发放',
    'coupled':r'coupled|refractory|adaptation|fatigue|readiness|双态|双状态|不应期|就绪',
    'gradient':r'\.backward\(|torch\.optim|adamw|sgd\(|jax\.grad|autograd|梯度|反向传播',
    'owner':r'CellPartitionOwner|NeuronRuntime|CellParameterBundleOwner|CellRoleKernel|SparseConfig',
    'zero_shot':r'weight.space|hand.writ|hand.cod|manually.assigned|no.gradient|gradient.free|no.bp|手写权重|手填|预填|零梯度',
    'hcsn':r'HCSN|RR[-_]?SNN|rollover.?(risk|kernel)',
    'artifact':r'safetensors|tensor.bundle|HMCELL|HCSNQ00|state_dict|checkpoint|参数包'
})
REGEX={k:re.compile(v,re.I) for k,v in TOPICS.items()}
def digest(b):return hashlib.sha256(b).hexdigest()
def scan(root,ids):
    env={'HOME':str(Path.cwd()),'PATH':'/usr/bin:/bin','LC_ALL':'C','GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':os.devnull}
    with tempfile.TemporaryFile() as inp:
        inp.write(''.join(x+'\n' for x in ids).encode())
        inp.seek(0)
        with subprocess.Popen(['git','cat-file','--batch'],cwd=root,env=env,stdin=inp,stdout=subprocess.PIPE) as p:
            try:
                for k,size in ids.items():
                    header=p.stdout.readline()
                    assert header==f'{k} blob {size}\n'.encode(),k
                    b=p.stdout.read(size)
                    assert len(b)==size and p.stdout.read(1)==b'\n'
                    assert hashlib.sha1(b'blob '+str(size).encode()+b'\0'+b).hexdigest()==k
                    text=None
                    if b'\0' not in b:
                        try:text=b.decode('utf8')
                        except UnicodeError:pass
                    hits=[] if text is None else [t for t,r in REGEX.items() if r.search(text)]
                    yield k,size,digest(b),text is not None,hits
                assert p.stdout.read()==b'' and p.wait()==0
            finally:
                if p.poll() is None:p.kill()


def added(git,root):
    folder=root/'scan-graph'
    selected=(folder/'new.txt').read_text().splitlines()
    assert len(selected)==20909 and len(set(selected))==len(selected)
    load_missing(selected,180)
    sizes=git('cat-file','--batch-check=%(objectname) %(objecttype) %(objectsize)',stdin=('\n'.join(selected)+'\n').encode()).decode().splitlines()
    assert len(sizes)==len(selected) and all(row.split()[1]=='blob' for row in sizes)
    ids={x.split()[0]:int(x.split()[2]) for x in sizes}
    assert list(ids)==selected
    (folder/'new.sizes').write_text('\n'.join(sizes)+'\n')
    totals=Counter();hits=Counter()
    print('scan',len(ids),sum(ids.values()),max(ids.values()),flush=True)
    with (folder/'new.records').open('w') as fp:
     for j,(s,n,h,utf,topics) in enumerate(scan(root,ids)):
      if not j%2000:print('verified',j,flush=True)
      totals['objects']+=1
      totals['bytes']+=n
      if utf:
       totals['text']+=1;totals['textBytes']+=n
       if topics:totals['any']+=1
      hits.update(topics)
      fp.write('%s\t%d\t%s\t%d\t%s\n'%(s,n,h,int(utf),','.join(topics)))
    report=dict(new=totals,topics=hits,sha=digest((folder/'new.records').read_bytes()))
    print(json.dumps(report),flush=True)
    (folder/'new.summary').write_text(json.dumps(report,sort_keys=True,indent=1)+'\n')

from collections import Counter
def inventory(git,root,roots):
    reg=re.compile(rb'hepta.*(?:neuron|cell)|neuron|stem[-_. ]?(?:cell|core|foundation)|theta|spiking|weight[-_. ]?(?:edit|program)|parameter[-_. ]?field|free[-_. ]?boundary|renewal|hcsn|rsi[-_]|rollover|event[-_]?driven',re.I)
    text_code=set(b'py pyi ts mjs cjs js jsx tsx java c h cc cpp cxx hpp hxx rs go kt kts swift lua scala php sh bash jl m mm hepta hia sc lean coq v r sql rb cs cu metal proto ml as cddl idl cmake wasmtext ipynb'.split())
    text_docs=set(b'md mdx rst tex txt org adoc wiki'.split())
    other_text=set(b'yaml yml toml json jsonl ndjson cfg ini log properties env xml csv tsv html htm'.split())
    folder=root/'scan-graph'
    known=set((folder/'strict.txt').read_text().splitlines())|set((folder/'old.txt').read_text().splitlines())
    source=set();docs=set();formats=set();broad=set();all_files=set()
    levels=sorted(folder.glob('*.children'))
    keys=set(roots)
    for p in levels:keys.update(p.read_text().splitlines())
    assert len(keys)==114510
    for j,(obj,raw) in enumerate(consume(git,sorted(keys),step=100)):
        for kind,name,oid in unpack(raw):
            if kind!='b' or oid in known:continue
            all_files.add(oid)
            tail=name.rsplit(b'.',1)[-1].lower()
            if tail in text_code:source.add(oid)
            elif tail in text_docs:docs.add(oid)
            elif tail in other_text:formats.add(oid)
            if reg.search(name):broad.add(oid)
        if not j%25000:print('count',j,len(all_files),flush=True)
    out={}
    sets={'all_other':all_files,'broad_surface':broad,'outside_code':source,'outside_docs':docs-source,'outside_text':formats-source-docs,'outside_rest':all_files-source-docs-formats}
    for k,ss in sets.items():
        b=''.join(t+'\n' for t in sorted(ss)).encode()
        (folder/(k+'.list')).write_bytes(b)
        out[k]=[len(ss),hashlib.sha256(b).hexdigest()]
    out['priority_total']=len(source|docs|broad)
    out['prior_strict_union']=len(known)
    (folder/'outside.summary').write_text(json.dumps(out,sort_keys=True)+'\n')
    print(json.dumps(out),flush=True)

def routes(git,root,roots):
    # One shortest representative path per tree. A blob may occur in other trees under other names.
    folder=root/'scan-graph'
    info={r:(b'',r) for r in roots}
    strict=set((folder/'strict.txt').read_text().splitlines())
    new=set((folder/'new.txt').read_text().splitlines())
    blobs={}
    todo=sorted(roots)
    for depth in range(20):
        future=set()
        for parent,raw in consume(git,todo,step=64):
            prefix,r=info[parent]
            for k,name,oid in unpack(raw):
                path=prefix+name
                if k=='t':
                    if oid not in info:
                        info[oid]=(path+b'/',r)
                        future.add(oid)
                elif k=='b':
                    rank=(0 if b'hcsn' in path.lower() else 1,len(path))
                    row=(rank,path,r)
                    if oid not in blobs or row<blobs[oid]:blobs[oid]=row
        print('depth',depth,len(info),len(blobs),flush=True)
        todo=sorted(future)
        if not todo:break
    assert not todo and len(info)==114510 and strict<=blobs.keys()
    raw=b''.join((k+' '+r+' ').encode()+path.hex().encode()+b'\n' for k,(_,path,r) in sorted(blobs.items()))
    (folder/'paths.hex').write_bytes(raw)
    print('routes',len(blobs),len(set(blobs)-strict),hashlib.sha256(raw).hexdigest(),flush=True)
    rows={}
    for line in (folder/'new.records').read_text().splitlines():
        oid,n,h,utf,topics=line.split('\t')
        tk=set(topics.split(','))
        rows[oid]=tk
    assert set(rows)==new
    grouped={}
    for oid in new:
        path=blobs[oid][1].decode(errors='replace')
        k='/'.join(path.split('/')[:3])
        grouped.setdefault(k,Counter()).update(rows[oid]|{'files'})
    result=sorted(grouped.items(),key=lambda p:(-p[1]['files'],p[0]))
    (folder/'families.json').write_text(json.dumps(result,sort_keys=True))
    print('groups',len(result))
    print(json.dumps([(k,v['files']) for k,v in result[:25]]))

import time
def load_missing(keys,batch):
    known=walk.present()
    pending=sorted(set(keys)-known)
    if not pending:return
    assert all(re.fullmatch('[0-9a-f]{40}',k) for k in pending)
    print('missing',len(pending),flush=True)
    def request(group,retries=0):
        if disk()<22:raise ValueError('storage headroom')
        try:
            git('-c','http.version=HTTP/1.1','-c','fetch.negotiationAlgorithm=noop',
                'fetch','--quiet','--filter=tree:0','--no-write-fetch-head','--no-tags',
                '--no-recurse-submodules','origin','--stdin',
                stdin=('\n'.join(group)+'\n').encode(),timeout=100 if len(group)>1 else 280)
        except (subprocess.TimeoutExpired,RuntimeError):
            left=sorted(set(group)-walk.present())
            if not left:return
            if len(left)==1:
                if retries>=3:raise
                time.sleep(2**(retries+1))
                return request(left,retries+1)
            step=max(1,len(left)//3)
            for i in range(0,len(left),step):request(left[i:i+step])
    for i in range(0,len(pending),batch):
        request(pending[i:i+batch])
    assert not set(keys)-walk.present()

def audit(part,items):
 keys=sorted(items)
 assert len(keys)==len(set(keys)) and all(len(x)==40 for x in keys)
 print('START',part,len(keys),flush=True)
 full=folder/('records_'+part)
 full.mkdir(exist_ok=True)
 for offset in range(0,len(keys),2500):
  group=keys[offset:offset+2500]
  dst=full/('%07d.tsv'%offset)
  if dst.exists():
   assert [s.split('\t')[0] for s in dst.read_text().splitlines()]==group
   continue
  if disk()<22:raise ValueError('storage headroom')
  load_missing(group,180 if part!='other_rest' else 90)
  specs=git('cat-file','--batch-check=%(objectname) %(objecttype) %(objectsize)',stdin=('\n'.join(group)+'\n').encode()).decode().splitlines()
  assert len(specs)==len(group) and all(row.split()[1]=='blob' for row in specs)
  ids={row.split()[0]:int(row.split()[2]) for row in specs}
  assert list(ids)==group
  lines=[]
  for oid,size,sha,utf,hits in scan(root,ids):
   lines.append('%s\t%d\t%s\t%d\t%s\n'%(oid,size,sha,int(utf),','.join(hits)))
  tmp=dst.with_suffix('.tmp')
  tmp.write_text(''.join(lines))
  tmp.replace(dst)
  print(part,offset+len(group),flush=True)
 roll=hashlib.sha256()
 result=Counter();topics=Counter()
 for t in sorted(full.glob('*.tsv')):
  data=t.read_bytes();roll.update(data)
  for row in data.decode().splitlines():
   oid,n,sha,txt,hits=row.split('\t')
   result['objects']+=1;result['bytes']+=int(n)
   if txt=='1':result['text']+=1;result['textBytes']+=int(n)
   if hits:
    result['any']+=1
    topics.update(hits.split(','))
 assert result['objects']==len(keys)
 out=dict(group=part,totals=result,topics=topics,records=roll.hexdigest())
 (folder/('summary_'+part+'.json')).write_text(json.dumps(out,sort_keys=True,indent=1)+'\n')
 print('DONE',json.dumps(out,sort_keys=True),flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    root=walk.root=Path(sys.argv[1]).resolve()
    assert git('remote','get-url','origin').decode().strip()==walk.url
    assert git('rev-parse','--is-bare-repository').strip()==b'true'
    folder=root/'scan-graph'
    assert json.loads((folder/'forest.txt').read_bytes())==json.loads((D/'FOREST.json').read_bytes())
    heads=walk.reload()
    roots=sorted(set(v[2] for v in heads))
    def readlist(k):
        return set((folder/(k+'.list')).read_text().splitlines())
    for job in sys.argv[2:]:
        if job=='names':
            inventory(git,root,roots)
            routes(git,root,roots)
        elif job=='new':
            added(git,root)
        elif job=='earlier':
            audit(job,set((folder/'old.txt').read_text().splitlines()))
        elif job in ('related_names','other_docs','other_sources','other_text','other_rest'):
            broad=readlist('broad_surface')
            if job=='related_names':audit(job,broad)
            else:
                suffix='code' if job=='other_sources' else job[6:]
                audit(job,readlist('outside_'+suffix)-broad)
        else:raise ValueError('unknown group')
