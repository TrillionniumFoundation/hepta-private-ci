# Policy855 → generator Q1：模型与数值接线独立审阅

结论：固定候选281650ab9c84f747bf87d44b771c5837e12ae51b及本包调用切点，未发现本范围静态阻断。没有运行Python、Torch、候选、模型、AST、H或修改ref；不据此宣称实验可行、收益通过或部署。

## 1. 身份与真实阅读范围

完整读取新model 799行/42,699 B，SHA256 4a171e8563d4b87ebf1557560a1a6c6b737e8ee1908a8d7685bb9f99c63d61f8；旧model9c47234440eebd7d399b041f74fb47a5571bd6a1的既有全文审阅沿用。
MODEL_EXACT_DELTA ae38612552eefd6553d65fcfb0182eafcb0eb209的12项按序正向、逆序反向逐字恢复全源。两个后续loader形状/list替换也在同一重放内。
NeuralMedia完整类及9个原顶层函数逐字不变：tensor_words、soft_feedback、soft_quality、soft_partition、f32_units、text_probe、nonnegative_two_block、sparse_text_candidate、repair_text_roots。
完整读取合同59ad99cb1ad6cb1bc08941f390a4c784c8b30d67、RUN f3108a43d679e39e9b7ee3e7f6f0b68f19f35621及预算1cb5aaa17a2d3b7b618eb6a1a714e2d28e189615。
worker f0d5d3ff0284572b518254b349def4453a40a8ef只对常量、continuation_inputs、加载/保存、batch、train接受及eval后置、最终冻结检查作本次数值调用审；不是整782行I/O/生命周期独审。parent资源/完整工件审留给runtime。
原tree a7a224的strict_batch/improvement/content_summary/content_improvement重新逐字读；未执行。原codec/interval与新model的原repair继承此前审阅，不声称本轮重做所有科学闭包。

## 2. 完整权重加载与两个角色

独立按16块shape手工重算：827123词/3308492 B；policy_w/b为110+5词、460 B、字节区间[57088,57548)；其余14块827008词/3308032 B。没有把旧16块norm作为新14块norm。
from_checkpoint先核bytes长度及完整派生layout，array('f')按主机端序转换、有限[-4,4]逐词核，copy入零构造的CPU F32参数；未调initialized、pickle或torch.load。
完整checkpoint与layout重新导出必须同原字。转换若不能保持某个原词（包括特殊有限位型），准入失败而不是悄改checkpoint。
worker分别核旧dfa478完整baseline、旧layout原SHA、新ef11完整selected、旧/新policy及115词diff；只在独立derived_layout替换内容SHA。原layout不被写成新来源。
实际四份JSON的bytes/SHA与我此前已全读的result/manifest/selection/word_diff相等；新/旧binary身份与runtime独立60件角色表d593920相符。本peer没有重新读取全部60件或重新接收两个3.3MB binary。
入口固定855/coordinate106、原manifest/result完整状态及旧B=false；候选不会把P步骤的fixed-μ等号改称原B通过，也没有由SHA授予执行权限。

## 3. 梯度冻结确实保留φ(h)

两个policy参数requires_grad=False，GENERATOR_SHAPES显式排除它们；generator_only还核14块均requires_grad且非static、非factorized。
设a=(hθ,r,mask)，p=softmax(1.5 tanh(Wφa+bφ))。固定φ时
Dθp = Dsoftmax · diag(1.5 sech²(Wφa+bφ)) · Wφ,h · Dθh。
原policy/soft_partition函数未detach h；autograd.grad只列14个generator参数，仍保上述链以及反馈经flow影响后续policy的链。冻结参数更新不等于冻结概率/count law。
active_shapes同时控制梯度、F64 norm、梯度摘要和soft更新。STEP=1/8及盒clip保持；新口径是14块norm，浮点范数/soft step不是整个proposal的严格最小范数或总半径结论。
原joint soft surrogate与离散序列化目标有差异；本实现仍明确actual_serialized_objective_gradient_claimed=false。该梯度只是候选生成，不以代理损失代替真实CE∧B。
repair内冻结post-soft roots是原head修正的条件问题，不发生在上述soft梯度路径上；只改head0，全部旧F32 margin/UTF8/整数R8终检不变。
soft更新和repair之后，model原φ、进入时原φ和candidate原φ三份460 B必须逐字相等；保存每个checkpoint与结束状态再次核同，包含负零等位型，不只torch.equal。

## 4. 实际caller与接受基线

worker明确单chain、ROUNDS=1，用from_checkpoint选后完整ef11加载，再fresh构建8train全部树。
先对选后855的72节点原F32概率、合法counts、584叶counts、原strict区间字段及固定μ四品质作全等门；不回退P前interval或只匹配摘要。
propose实际以generator_only=True、factorized=False调用。完整proposal checkpoint及诊断先保留，再fresh重建candidate全8树/字节/评分/count law。
真实接受是tree.improvement的L32(new)−U32(current)>2^-32与原content_improvement的四个精确固定μ增量>0且全路径完成的交集。
commit后完整更新current/old_report/old_content/checkpoint；HOLD保当前选后状态。未把repair成功、程序completed或fixed-μ等号充作模型通过。
decision先写出，随后eval_initial与eval_final均fresh构建；eval不选候选、步长或阈值。仍未添加policy-weighted κ floor，本peer不赋予该结论。
固定θ才可复用旧生成树；本步θ变化后即使460 B的φ完全相同，h/menu/bytes/p/counts/收益都须新算，caller按此办理。

## 5. 有界性与结论边界

新model只增加加载/块选择/检查，不改原4CPU/8wall协作repair、64sweep及R8真实终检。普通异常/外层deadline仍传播为本次失败，不伪装为一次完整修复或零成本。
合同600wall/576child/480–481CPU/1GiB/1CPU不变；实际时间/RSS/成功未知。旧计数schema继续用于未改repair核，不能把规范模型调用公式当完整运行trace。
本次数值切点独算32×76=2432 payload、每bundle≤2490368 B；原13907864 child cap加79691776 bundle再加524288父保留=94123928 B<96MiB，余6539368 B。这是合同算术；完整目录/cap/父生命周期由独立资源peer审核。
raw bundle全保存是新增可复核内容；本peer不执行decode/quality重评分，旧920缺失的反事实媒体也没有被追补。repair logits/梯度数组仍未完整保存。
当前J仍是固定样本、η=1、原depth fee的同任务CE；不含离线搜索/训练CPU的部署总费用。没有自然总体、生产common profile、shared-NN全局最优、critic或owner提交保证。
因此本候选静态上实现了交替合同中的一个G候选入口与真实接受门；是否HOLD、实际μ/CE增益及资源是否够，必须由唯一正常运行原件给出。源码无需因本peer修改。
