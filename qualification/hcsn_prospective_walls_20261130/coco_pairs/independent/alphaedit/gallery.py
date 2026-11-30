"""Counterfactually exchange actual saved gallery vectors while scoring unused captions."""
import json
from pathlib import Path
import numpy as np
import torch
from study import HERE, SEEDS, POSITIONS, OTHER, load_inputs, rank_one, normalize, digest


def reverse(images, text, own, targets):
    sim=images@text.T
    rows=[]
    for j,i in enumerate(POSITIONS):
        good=np.arange(len(images))==i
        caps=np.flatnonzero(own==i)
        values=[rank_one(sim[:,k],good)[0] for k in caps if k!=targets[j]]
        rows.append(np.mean(values,axis=0))
    return np.stack(rows)


@torch.inference_mode()
def main():
    all_rows={}
    for s in SEEDS:
        ctx=load_inputs(s,False)
        layer=ctx['model'].img.readout
        banks={}
        for prefix in ('study','joint'):
            archive=HERE/f'{prefix}-{s}-heads.npz'
            expected=json.loads((HERE/f'{prefix}-{s}.json').read_text())
            assert digest(archive)==expected['heads_sha256']
            for key,weight in np.load(archive).items():
                name=key if prefix=='study' else 'joint_'+key
                banks[name]=(weight,expected['rows'][key]['other_captions_t2i'])
        base=normalize(ctx['base_raw']).numpy()
        get=lambda a:reverse(a,ctx['text'].numpy(),ctx['own'],ctx['targets'])
        f0=get(base)
        res={}
        for name,(weight,expected) in banks.items():
            layer.weight.copy_(torch.from_numpy(weight))
            edit=normalize(layer(ctx['keys'][2048:])).numpy()
            pos=base.copy();pos[POSITIONS]=edit[POSITIONS]
            neg=base.copy();neg[OTHER]=edit[OTHER]
            fp=get(pos);fn=get(neg);fall=get(edit)
            assert np.max(np.abs(fall.mean(0)-expected))<1e-12
            p=(fp-f0+fall-fn)/2
            n=(fn-f0+fall-fp)/2
            assert np.max(np.abs(p+n-(fall-f0)))<1e-12
            res[name]={k:v.mean(0).tolist() for k,v in
                       [('base',f0),('only_edited_8',fp),('only_unedited_248',fn),('all',fall),('eight_contribution',p),('rest_contribution',n)]}
        all_rows[str(s)]=res
    (HERE/'gallery.json').write_text(json.dumps(all_rows,indent=2,allow_nan=False)+'\n')
    table=['# 编辑外图片对语义反查分数的影响','',
           '使用三组已训练权重、原 256 张开发图和 8 张预定编辑图各自剩余的 4 条说明。图库有 256 个候选，文字向量均固定。只替换 8 张图的向量、只替换其余 248 张，或把两组同时替换，重算同一说明到图片的 R@5。以下为等权种子与图片均值，单位是百分数。','',
           '|方法|基础图库|只替换 8 张编辑图|只替换 248 张其他图|全替换|编辑图贡献（百分点）|其他图贡献（百分点）|',
           '|---|---:|---:|---:|---:|---:|---:|']
    for name in all_rows['17']:
        row=[name]+[f"{np.mean([all_rows[str(s)][name][k][1] for s in SEEDS])*100:.2f}" for k in ('base','only_edited_8','only_unedited_248','all','eight_contribution','rest_contribution')]
        table.append('|'+'|'.join(row)+'|')
    table.extend(['',
          '两组贡献取各自先替换和后替换两种次序的平均边际变化，两列相加等于完整增益。每次开关同时替换八张编辑图，故该列同时含该图真阳性和另外七张已编辑竞争图的变化；可区分编辑对象集合与其他 248 张竞争图。排名变化不等同于向量语义相似度变化。此表使用同一固定的开发集，仅用于定位之前看到的反查变化。'])
    (HERE/'GALLERY.zh.md').write_text('\n'.join(table)+'\n')
if __name__=='__main__':
    torch.set_num_threads(1)
    main()
