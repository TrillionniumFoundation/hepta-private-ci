"""Classify validated uncompressed Git bytes. Never import scanned code or unpack data."""
import hashlib,json,sys,subprocess,tempfile,os,re
from collections import Counter
from pathlib import Path
from packs import read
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
def run(root,inputs,out):
    ids={}
    for file in inputs:
        z=read(file)
        if set(ids)&set(z):raise ValueError('duplicate object')
        ids.update(z)
    masks=[]
    totals=Counter()
    topics=Counter()
    direct=Counter()
    for j,(k,size,s,txt,hits) in enumerate(scan(root,ids)):
        mask=sum(1<<i for i,t in enumerate(REGEX) if t in hits)
        masks.append((k,s,size,txt,mask))
        totals.update(n=1,size=size,utf8=int(txt),utf8_bytes=size*txt,no_text=int(not txt),
                      matched=int(bool(hits)),five=int({'direct','theta','field','neuron_cell','rsi'}<=set(hits)),
                      direct_large_control=int({'direct','large','control'}<=set(hits)),
                      programmed_owner=int({'owner','zero_shot'}<=set(hits)))
        topics.update(hits)
        if 'direct' in hits:direct.update(hits)
        if (j+1)%2000==0:print(j+1,totals['size'],flush=True)
    blob=''.join(f'{k}\t{s}\t{n}\t{int(txt)}\t{mask:x}\n' for k,s,n,txt,mask in masks).encode()
    meta=dict(totals=totals,topics=topics,with_direct=direct,order=list(REGEX),
      digest=digest(blob),inventory=digest(b''.join(t.read_bytes() for t in inputs)),
      script=digest(Path(__file__).read_bytes()))
    for f,b in [(out.with_suffix('.tsv'),blob),(out.with_suffix('.json'),(json.dumps(meta,sort_keys=True,indent=1)+'\n').encode())]:
        if f.exists():
            if f.read_bytes()!=b:raise ValueError('result changed')
        else:
            with f.open('xb') as w:w.write(b)
    print(totals,flush=True)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    root,out,*src=map(Path,sys.argv[1:])
    run(root,src,out)
