# PFT并发分支最新增量审阅

日期2026-12-31，固定research/pft-joint-transport-20261229-9712分支9dca78b58e13f1caa854edbb44e876f1a9030ef8。相较旧2da669945b4c58f18825242166d84dc0fb23ea94，已读提交列表有27个后续提交；根节点读取四个关键提交的清单及七份相关正文/公开结果，未合并分支或重跑科学。这是限定增量审阅，不是全分支逐行审计。

## 实际模型进展

[f2083b1报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f2083b1f64159df99676eb64cf7ead0c56fdd7d3/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/RESEARCH_PROGRESS_R3_ZH.md)记录母模型321,908,995参数，两份父版本共2次加载、98次前向。科学wall287.849秒、CPU257.059秒、峰值RSS2,413,645,824字节；每父32构造、16保护、1开发，开发输入已暴露，独立holdout为0。

[公开原件复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f2083b1f64159df99676eb64cf7ead0c56fdd7d3/research/pft_inverse_boundary_20261231_debb7f791085/real_checkpoint_edit_v2/live_checkpoint/ACTUAL_V3_CONTENT_VERIFICATION_PUBLIC.json)报告三份NPZ合计4,925,175字节、491项检查。根节点读取公开记录及解释，没有本轮重读私有NPZ或执行这些检查。旧v3实测不能归给新v4。

报告另给出两父各一个联合GELU预算不可达见证。根节点尚未独立重算，不能扩大到任意FP32 LoRA因子或全模型。云候选请求仍RECONCILIATION_REQUIRED、无候选接受及释放确认；它与本HCSN非负posterior的原未知请求分别记录。

## 解析编辑理论

[稀疏头KL正文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/29a9c104c54375a288177268bcd91d1f3eb34709/research/pft_stable_transport_20261230_9712/kl_theory_and_ffcf_review_v1/sparse_head_kl_theory_v1/SPARSE_HEAD_EXACT_KL_AND_PROTECTED_CONSTRUCTION_V1_ZH.md)已全文阅读。主体和未绑定输出头的非编辑行固定时，KL(父||新)精确压缩到|J|+1项。满足全词表间隔的单前缀最优概率由
t-p_y=sum_c(p_c-t/a_c)_+，
q_y=t，q_c=min(p_c,t/a_c)
确定。KKT等式乘子1、严格凸性及归一性给唯一解；它可用有限排序求解，无需主体BP。

保护特征K、目标H和保护补空间投影P固定时，若G=H^T P H正定，DeltaW=D*G^-1 H^T P实现共同最优logit差。G奇异须先验值域兼容性。物理Cell可聚合H_s^T H_s、K_s^T K_s、K_s^T H_s，再广播共同系数恢复所属块；稠密零空间坐标不能当作物理所有权。

根节点静审未发现上述限定实数结论的数学阻断。它需要已知母模型、特征、logits和目标/保护结构；不识别仅由单个input/output给出的任意权重。log/exp数值、条件数、真实写回和保持门仍需验证。

与HCSN可形成两类明确编辑：首达/再生矩约束确定动力学参数，冻结表示后的保护构造确定读出参数。若表示也改变，原保护特征随之改变，必须建立联合合同；当前没有把这项组合称作完成或训练优势。

## 工程版本与原实测

读取8a13999的feature_extractor_v4说明：补充终态持久化、attempted/returned/validated计数及完整依赖版本集合；其有限标准库检查没有执行模型。读取9dca78b的extractor_receipt_repair_v1/public/REPAIR_RESULT_R2_ZH.md：另一份R2修复报告22案例/108断言、完整子进程wall0.263341秒、CPU0.253496秒、模型调用0。两版本尚需协调，不能把一份SHA的资格赋予另一份，也不应重跑已有98次前向。

## 外部资料核对与方法选择

根节点已直接打开作者的[Sparks of Weight-Space Programming](https://rikiyat.github.io/blog/weight-space-programming/)页面、[A Systematic Study into Weight-Space Programming](https://arxiv.org/abs/2612.48142)、[Weight-Space Programming as Compilation](https://arxiv.org/abs/2612.46094)和[WeightCode](https://arxiv.org/abs/2611.25476)原始页面。后三者仍标为预印本，不能列作已发表顶会成果。

作者页面与WeightCode报告定向编辑、可复用权重程序的成功案例；12月30日系统研究则报告，其受测视觉/语言任务中最强程序大量依赖数据拟合，表现仍未超过BP。编译路线使用明确程序规格，和欠定端点反演所含信息不同。这些是作者报告，不是本项目复现实测。

本项目应继续固定算子语义、记录生成编辑程序和全部前向/求解成本、保留任务保持门，核对真实字节写回并使用新独立数据比较。HIA负责有明确语义的核、规则编译、参数块约束与安装/回退；性能优势须由同质量实测建立。
