"""Audit classifiers for supplied UTF-8 content. Never execute the inspected source."""
import ast
import re
import warnings

TOPICS={
'architecture':r'architectur|topolog|backbone|foundation.?model|spiking.?network|stem.?cell|架构|主干|基座|干细胞|拓扑',
'renewal':r'renewal|refractor|first.?passage|rollover|renewal.?hazard|更新过程|不应期|首达|展期',
'HIA':r'(?<![a-z])hia(?:asm|c|32|64)?(?![a-z])|\.hepta\b',
'PFT':r'(?<![a-z])pft(?![a-z])|parameter.?field|参数场',
'weights':r'weight[ _-]?(?:writ|patch|edit)|(?:direct|closed.?form|forward|online|exact|sequential)[ _-]+(?:edit|writ|solv)|model.edit|编辑权重|权重(?:编辑|写入|改写|补丁)|直接(?:求解|赋权|编辑|写入)|顺序编辑',
'compact':r'compact|closed.form|ridge|least.squares|orthogonal|sufficient.statistic|低秩|紧凑|充分统计|岭回归|闭式|最小二乘|正交',
'retention':r'retention|forgetting|preserv|rollback|catastrophic|reversib|撤销|遗忘|回滚|持续编辑|保留率|保护集|干扰率',
'transfer':r'transfer|held.?out|generaliz|out.of.domain|unseen|cross.task|泛化|留出|迁移|跨任务|域外|未见',
'language':r'language.?model|lexicon|wikitext|perplexity|tokenizer|bit[s]?/(?:byte|character)|语言模型|词表|字节预测|困惑度|字符预测',
'scale':r'(?<![a-z0-9])(?:0\.[15]|1)[ _-]?b(?:illion)?(?![a-z0-9])|billion|1[, _]0[0-9]{2}[, _][0-9]{3}[, _][0-9]{3}|十亿|10\s*亿',
'control':r'ablation|counterfactual|comparison|baseline|shuffl|matched.budget|消融|对照|反事实|基线|打乱|等时',
'negative':r'negative result|counterexample|did not (?:improve|reach|pass|meet)|no (?:evidence|gain|advantage)|fails? to (?:meet|reach|improve)|underperformed|worse than|inferior to|rejected|未通过|未达到|失败|反例|负结果|阴性|差于|劣于|不支持|没有优势|无增益|退化',
'measured':r'(?:[0-9]\.[0-9]+|\d+\s*(?:%|pp\b|/\d+|个百分点)).{0,32}|(?:[0-9]+\s*×\s*[0-9]+)',
}
PATTERNS={k:re.compile(v,re.I) for k,v in TOPICS.items()}
NEGATIVE=re.compile(TOPICS['negative'],re.I)
QUANTITATIVE=re.compile(r'(?:\d+\.\d+|\d+\s*%|\d+\s*/\s*\d+)')
def profile(content,language):
    flags=''.join('1' if r.search(content) else '0' for r in PATTERNS.values())
    if language in ('Markdown','PlainText'):
        han=len(re.findall('[\u3400-\u9fff]',content))
        latin=len(re.findall('[a-zA-Z]',content))
        script='Han' if han>=50 and han*4>=latin else 'mixed' if han>=50 else 'Latin' if latin>=50 else 'short_or_other'
        negative=0
        for line in content.splitlines():
            if NEGATIVE.search(line) and QUANTITATIVE.search(line):
                negative+=1
    else:
        script='code'
        negative=0
    return flags,script,negative

LABELS=('backward','autograd_grad','adam','solve','least_squares','linear_algebra','ridge','fraction','model_inference','assert','explicit_raise')

def flags(data):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        root=ast.parse(data.decode('utf-8'))
    values=set()
    for n in ast.walk(root):
        if isinstance(n,ast.Assert):
            values.add('assert')
        elif isinstance(n,ast.Raise):
            values.add('explicit_raise')
        elif isinstance(n,ast.Call):
            f=n.func
            name=(f.attr if isinstance(f,ast.Attribute) else f.id if isinstance(f,ast.Name) else '')
            if name=='backward': values.add('backward')
            if name=='grad' and isinstance(f,ast.Attribute):
                p=f.value
                if (isinstance(p,ast.Name) and p.id=='autograd') or (isinstance(p,ast.Attribute) and p.attr=='autograd'):
                    values.add('autograd_grad')
            if name in ('Adam','AdamW'):values.add('adam')
            if name=='solve':values.add('solve')
            if name=='lstsq':values.add('least_squares')
            if name in ('svd','eigh','qr','pinv','cholesky','solve_triangular'):values.add('linear_algebra')
            if name in ('Ridge','RidgeCV','ridge','fit_ridge','solve_ridge'):values.add('ridge')
            if name=='Fraction':values.add('fraction')
            if name in ('inference_mode','no_grad'):values.add('model_inference')
    return ''.join('1' if k in values else '0' for k in LABELS)


