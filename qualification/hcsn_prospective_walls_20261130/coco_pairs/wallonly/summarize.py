"""Summarize nine sealed boundary-only dual encoders and their within-weight controls."""
from pathlib import Path
import json
import statistics
import numpy as np
from seal import HERE,ROOT,SEEDS,read,sha

NAMES={'full':'双层，仅边界，动态双价','no_put':'双层，仅边界，关闭看跌力','constant':'双层，仅边界，常数双价','legacy-price':'原单层定价与混合读出','legacy-lif':'原硬脉冲 LIF','legacy-transformer':'原 Transformer','cca':'像素/词频直接 CCA'}

def main():
    s=read(HERE/'training-seal.json')['selections'];result=read(HERE/'results.json')
    mode=read(HERE/'intervention.json');source=read(HERE/'external_source.json');graph=read(HERE/'graph-check.json');check=read(HERE/'recompute.json')
    assert mode['primary_sha']==sha(HERE/'results.json') and result['training_seal_sha']==sha(HERE/'training-seal.json')
    get=lambda data,key:[data['cca']] if key=='cca' else [data[f'{key}-{n}'] for n in SEEDS]
    pooled=lambda rows,field='mean',kk=1:float(np.mean([r[field][kk] for r in rows]))
    score=lambda tag,key,field='mean':pooled(get(result['rows'][tag],key),field)
    pct=lambda x:f'{100*x:.3f}'
    text=['# 实际双层纯边界 HCSN 的第三图库检验','',
          '图片塔与文字塔各包含两个真正按时推进的四格群体层。每个单元只向下一层输出当前 log 边界相对基准的变化。第二层只接收这些边界，经时间掩码平均后直接送入共同的线性归一化检索头。图文共同训练，三个注册条件各训练三个种子。主要终点来自第三块在方法冻结前尚未评分的 512 张 COCO 图及 '+str(source['captions'])+' 条真实说明。','',
          '给定局部驱动 u，输出边界位移为 w=log(1+G tanh u)。对有限 u，导数为 G·sech²(u)/(1+G tanh u)。四格生存质量先输运，再把吸收质量作为该单元的连续发放量，下一时刻通过 0.25 倍的本地反馈与既有墙位置共同改变 u。权益项依赖生存质量重心与恢复位置的差；看跌项从漂移中减去依赖期权值的量。每单元都保留这些局部状态。跨层张量只有 32 个 w，下层事件流和定价不进入上层的输入矩阵。在两端使用同一类单元，既保留了价格影响后续阈值的通路，又清楚规定了信号是怎样走到输出的。','',
          '## 预注册的两个主要效果','',
          '|第三图库，完整双价减对照|图均衡双向 R@5 差（百分点）|按图片配对的 95% 区间（百分点）|',
          '|---|---:|---:|']
    for key in ('no_put','constant'):
        d=result['paired']['third'][key];ci=d['interval'][1]
        text.append(f"|{NAMES[key]}|{pct(d['mean'][1])}|[{pct(ci[0])}, {pct(ci[1])}]|")
    text+=['','区间固定该图库和三个已训练种子；先对种子配对差取平均、再用预定随机种子重抽 512 个图片查询 5,000 次。统计单位是图。官方同一图像的多条说明在文查图方向先在图内平均。','',
           '## 同输入的实际检索结果','',
           '|方法|已知第一图库 双向 R@5 %|已知第二图库 双向 R@5 %|新第三图库 双向 R@5 %|新图库图查文 R@5 %|新图库文查图 R@5 %|新图库三个种子的双向 R@5 %|',
           '|---|---:|---:|---:|---:|---:|---|']
    for key,name in NAMES.items():
        vals=[pct(score(tag,key)) for tag in ('first','second','third')]
        vals.extend([pct(score('third',key,'image_to_text')),pct(score('third',key,'text_to_image'))])
        seeds=' / '.join(pct(r['mean'][1]) for r in get(result['rows']['third'],key))
        text.append('|'+'|'.join([name,*vals,seeds])+'|')
    text+=['','对第三图库的三个传统/既有对照和直接 CCA，还有以下同一批图片上的描述性配对差。','',
           '|完整双层 HCSN 减对照|R@5 差（百分点）|固定图库 95% 区间（百分点）|','|---|---:|---:|']
    for key in ('legacy-price','legacy-lif','legacy-transformer','cca'):
        d=result['paired']['third'][key];lo,hi=d['interval'][1]
        text.append(f"|{NAMES[key]}|{pct(d['mean'][1])}|[{pct(lo)}, {pct(hi)}]|")
    text+=['','## 固定同一组训练权重后关闭看跌力','',
           '在完整双价模型上，仅在评分时关闭指定层的 put 对漂移反馈，两个模态同步干预，直接检验模型真实使用的路径。','',
           '|开关|完整减关断的双向 R@5 差（百分点）|固定图库 95% 区间|图像单位向量平均 L2 位移|文字单位向量平均 L2 位移|',
           '|---|---:|---:|---:|---:|']
    for key,name in [('lower','仅第一层'),('upper','仅第二层'),('both','两层')]:
        d=mode['contrasts'][key];lo,hi=d['ci'][1];rr=[mode['rows'][f'{key}-{i}'] for i in SEEDS]
        dx=np.mean([r['image_unit_l2_drift']['mean'] for r in rr]);dt=np.mean([r['caption_unit_l2_drift']['mean'] for r in rr])
        text.append(f"|{name}|{pct(d['full_minus_cut'][1])}|[{pct(lo)}, {pct(hi)}]|{dx:.5f}|{dt:.5f}|")
    text+=['','## 计算成本和机制核查','',
           '|训练臂|各塔合计参数 / 可训练|三个种子所选步|平均优化秒 / 256步|平均冷启动到封存秒|平均训练对/优化秒|峰值 RSS MiB（最大）|',
           '|---|---:|---|---:|---:|---:|---:|']
    for key in ('full','no_put','constant'):
        rr=[s[f'{key}-{i}'] for i in SEEDS]
        avg=np.mean([r['optimizer_s'] for r in rr]);cold=np.mean([r['cold_process_to_seal_seconds'] for r in rr])
        text.append(f"|{NAMES[key]}|{rr[0]['parameters']} / {rr[0]['trainable_parameters']}|"+' / '.join(str(r['selected']) for r in rr)+
                    f"|{avg:.2f}|{cold:.2f}|{8192/avg:.2f}|{max(r['peak_rss_KiB'] for r in rr)/1024:.1f}|")
    text+=['','每种子同一个初始可训练状态及同样八千一百九十二个采样图文对，三个方案都经历 256 次 AdamW 更新，第 64/128/256 步按开发集图均衡 R@5 选优。正式运行逐个单线程。降低内存前两个中断的尝试报告到第 192 和 64 步，分别累计至少 35.18 和 16.42 秒优化时间；这些尝试没有进入上表、选择或评分。正式训练每四步做精确激活重算，相同浮点输入上 27 个张量的梯度和前向最大差均为 '+str(check['backward_max_error'])+'。','',
           '在实际端口插入钩子时，第二层输入只依赖第一层输出的当前边界；固定该端口后更换文字输入，最终输出差为 0。末层读出与显式池化末层边界一致。逐箱固定输入、原始权重相同而只关闭看跌漂移时，第一个边界值保持相同，随后边界可相差 '+f"{graph['full']['later_max']:.6f}"+'；因此存在经局部输运和发放带回之后边界的真实因果路径。这里转移的是校准合约后定义的模型边界，不等于已证明真实生物神经元在求解企业最优违约时停问题。','',
           '来源包含第三批 '+str(source['jpeg_bytes'])+' 字节原始 JPEG 的逐图 SHA、分箱后视觉数组以及数据身份。使用官方说明和归档视觉数值，restore_third.py 可逐字节还原完整评估输入。三组数据均互斥；前两个图库此前已使用，不作为新前瞻验证。完整逐种子结果、每图配对、区间和固定权重干预均保存在同目录。研究只测试固定尺度的图文检索编码器，训练时钟包含本地单核实现成本。']
    text+=['','## 第三图库完整编码的单线程推理用时','',
           '先装载权重，再测第三图库同样的 512 张图和 '+str(source['captions'])+' 条说明。神经方法使用同样的 64 个一批；CCA 直接使用未分批的像素矩阵与逐句词表平均，两种实现也影响其时间。每方法每种子单次前向，神经方法按种子平均；检索相似度排序、输入下载、模型加载均在计时外。','',
           '|方法|512 张图的秒数|整库说明的秒数|图像/秒|说明/秒|','|---|---:|---:|---:|---:|']
    for key,nm in NAMES.items():
        group=get(result['third_cpu_encoder_seconds'],key)
        ti=np.mean([v['image'] for v in group]);tc=np.mean([v['caption'] for v in group])
        text.append(f"|{nm}|{ti:.4f}|{tc:.4f}|{512/ti:.1f}|{source['captions']/tc:.1f}|")
    text[2:2]=[f"三个种子均完成 256 步 BP，纯边界双价网络在新图库上的图均衡双向 R@5 为 {pct(score('third','full'))}%。单独关闭看跌反馈力得到 {pct(score('third','no_put'))}%，将两个价格冻结为初始参考值得到 {pct(score('third','constant'))}%。完整网络确实能训练，两项预注册配对区间均未给出动态双价带来正向净增益的证据。直接 CCA 得到 {pct(score('third','cca'))}%，在本图库上明显高于完整网络。",'']
    replay=HERE/'third-replay.json'
    if replay.is_file():
        verification=read(replay)
        agg=max(v['aggregate'] for v in verification['errors'].values());per=max(v['per_image'] for v in verification['errors'].values())
        text+=['','## 独立部署重放','',
               f"从压缩归档重建全部 {verification['portable_models']} 个网络，并从训练封存的张量摘要验证身份。使用另一套多正例与并列处理实现重算新图库，聚合指标最大绝对差 {agg:.3g}，逐图最大差 {per:.3g}。用查询计数矩阵独立重算两个主要配对区间，最大误差 {verification['independent_signed_pair_bootstrap_error']:.3g}。完整数字保存在 third-replay.json。"]
    (HERE/'REPORT.zh.md').write_text('\n'.join(text)+'\n')
if __name__=='__main__':main()
