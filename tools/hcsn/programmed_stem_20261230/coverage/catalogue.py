"""Content audit of the pinned doc corpus. Consumes a read-only directory keyed by Git blob."""
from collections import Counter
from hashlib import sha1,sha256
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'history_audit'))
import verify_index as tree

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
REGEX={k:re.compile(v,re.I) for k,v in TOPICS.items()}

def manifest():
    rules=json.loads((tree.HERE/'COVERAGE.json').read_text())
    heads,roots,children,files=tree.load(rules)
    docs={}
    for branch in heads:
        commit,rows,pending=tree.expand(branch,heads,roots,rules['scope']['rootExtra'])
        if pending:
            raise ValueError("Need a complete branch index")
        for path,h in rows.items():
            if h not in docs:
                docs[h]=(commit,path)
    if len(docs)!=rules['coverage']['doc_blobs']:
        raise ValueError("index does not match coverage")
    return docs


def examine(source):
    docs=manifest()
    rows=[]
    missing=[]
    counts=Counter()
    matrix=Counter()
    total=0
    for h,(head,p) in sorted(docs.items()):
        file=source/h
        if not file.is_file():
            missing.append(h)
            continue
        b=file.read_bytes()
        if sha1(b'blob %d\0'%len(b)+b).hexdigest()!=h:
            raise ValueError('Git object mismatch '+h)
        raw=b.decode('utf-8')
        tags=[name for name,pattern in REGEX.items() if pattern.search(raw)]
        for i,t in enumerate(tags):
            counts[t]+=1
            for t2 in tags[i+1:]:
                matrix[t+'+'+t2]+=1
        total+=len(b)
        rows.append([h,str(len(b)),','.join(tags)])
    tsv='git_blob\tbytes\ttopics\n'+''.join('\t'.join(row)+'\n' for row in rows)
    facts=dict(indexed=len(docs),matched_sha1_and_utf8=len(rows),bytes=total,
               missing=len(missing),not_retrieved=missing,topics=counts,
               pairwise=matrix,patterns=TOPICS,table_sha256=sha256(tsv.encode()).hexdigest())
    return tsv,facts


if __name__=='__main__':
    tsv,stats=examine(Path(sys.argv[1]))
    if len(sys.argv)>2:
        dst=Path(sys.argv[2])
        dst.mkdir(exist_ok=True)
        for i in range(0,stats['matched_sha1_and_utf8'],800):
            ls=tsv.splitlines()
            (dst/('CORPUS_%02d.tsv'%(i//800))).write_text('\n'.join([ls[0]]+ls[i+1:i+801])+'\n')
        (dst/'COUNTS.json').write_text(json.dumps(stats,sort_keys=True,indent=2,ensure_ascii=False)+'\n')
    print(stats["matched_sha1_and_utf8"],stats["bytes"],stats['topics'])
