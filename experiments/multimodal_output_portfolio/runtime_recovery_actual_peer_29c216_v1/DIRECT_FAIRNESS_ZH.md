# 固定 mask15 Direct：独立设计审阅

## 审阅对象及判定

已全文阅读 `ndu_supervised_joint_actual_audit_v1/REVIEW_ZH.md` 和 `NEXT_DIRECT_CONTRACT_DESIGN.json`。此处接受的是一个可审的、同起点的一步训练对照设计，尚未批准作者未冻结的执行源码，也没有运行新的 Direct。

固定 mask15、同起点和同监督终端、独立自己的梯度、同一步长/归一化/box、一次候选的设计在其声明范围内公平。它补上“同一学习问题下 independently trained Direct”的缺项；不意味着 Direct 已全局最优，也不意味着两种方法的实际活跃图、函数类、算力成本完全相同。后述准入条件要由完整冻结源码及实际原件闭合。

## 一、必须保持的同一比较基础

起点只能是原 shared 一步训练之前的 NEW11：132,796 B / `4469f828165589704a4ed40ff5434f826e2a2677b06102d5a500fde7b70d4cd8`，结合原 58-array checkpoint 7,039,982 B / `558bf5238b608f08e05fbf2aba05b0c12e6e8a516c5622c41e4d7bba9ed85bd7`。不是 joint-after，也不是旧 B2 Direct 或重新置零。原 23 块、kernel、两行输入、缺失几何、价格、终端定义及已保存开发监督保持同字。

两行仍是 P18_08 / P31_06 已曝光开发数据。Direct 使用这些开发监督并不构成新的盲测；不得把已保存监督的复用描述成独立 holdout，也不能为了挑 Direct 的 step/mask 再查看 P17/P37 的目标。原 before terminal 的 alignment/四 ASCII 标签不得 after 重算，数值 SSE 的归一分母也不得改变。

源码 peer 时须核其实际准入绑定原 shared 科学 normal 四原件、完整源/归档、既有 independent reader 和 fixed terminal definition。之前 38 成员小 review ZIP 没有完整 Hepta normal；不能用程序 STATUS 代替原作业终态。这是源准入需要补的实际 pin，不是重复训练的理由。

## 二、Direct 训练目标及费用位置

令两行的同一 smooth terminal 为 t_i(θ)，原 mask15 静态费用为 c_i，context log words 为 l_i，ETA=4。固定训练目标应明确是

\[
J_D(\theta)=-\frac14\log\sum_i \exp(l_i)\exp[-4(t_i(\theta)-c_i)].
\]

这里不要求把保存 l_i 替换为重新计算的理想概率；应继承原实际 CE 同一 log-word 约定。若讨论实数导数，则固定正权下对应 posterior 为

\[
\omega_i=\frac{\exp(l_i-4(t_i-c_i))}
 {\sum_j\exp(l_j-4(t_j-c_j))},\qquad
\nabla J_D=\sum_i\omega_i\nabla t_i.
\]

费用对本轮 θ 的导数为零，但它仍影响 ω_i。除非已证明两行 c_i 完全相同，否则不能先对 gross 做 context CE 后再扣一个共同费用；更不能复制 shared 的 posterior seed。原设计 JSON 已准确写为每行先减 static_total[15]。原 review §7 的口语“context CE 再扣原静态 fee”应按此严格公式解释。

Direct 只付同一价格表规定的静态调用费用。不凭空补 dynamic entry、critic 或 continuation/C0 费来消掉 Direct 的成本优势。全算法实际运行的 CPU/内存/forward/编码/归档支出另列，与规范路径费用不是同一数。

## 三、容量与优化预算

同一 checkpoint 提供 11 个新参数块，但 mask15 common-static 的真实可训练路径只消费 T/I/A/V 各 weight、bias 共 8 块。modal_drive、critic_weight、critic_bias 的原词冻结，不应为“同容量”添加无关的数值路径；critic 的 owner 身份重绑可以是结构关联，但不能改其数值或记为训练。

因此正确报告是“可用参数存储起点相同，Direct 实际活跃 8 块，joint 活跃 11 块”，不是两者都训练了 11 块，也不是两种函数类完全相同。Direct 每块用自己的 g/max|g|，零梯度取零；step 1/16、同原 box、一次候选、无 line search。不能借 joint 的梯度、direction 或 after 权重。

训练预算比较应固定上限与监督机会，并分别记录实际工作。Direct 无需进行未被它的目标消费的 C0/VJP/物理 rollout，不能为了花满预算而做虚假工作。若 Direct 实际较便宜，这本身是方法比较的重要结果。相同一次 proposal 也不构成对所有优化器或全局最优的结论。

## 四、哪些 after 结果是主对照，哪些只是诊断

固定 mask15 是唯一训练菜单。更新后应 fresh 生成 Direct 自己的 2 行 × 16 静态组合，共 32 完整 bundles / 128 payloads，保留原序列化和 hard score。原 before 原件可在严格同来源下继承；不需重新运行 joint。全部拒绝、全零 direction、负收益和相等都要保留，不能重选 step 后只报正例。

主对照至少分开三列：Direct 固定 mask15 的 smooth objective、Direct 固定 mask15 的 hard external CE、对应真实费用/工作量。其 16 静态菜单的最佳值是开发集事后强诊断；不能把 target 上 argmax mask 当成免费可部署选择器。joint 的同-owner 16 菜单也只是同样的诊断，不能据此追认 independently trained Direct 已存在。

原 joint after 的 external CE 0.8044550327155113 与其同-owner best-static CE 0.8176315270711256，差为 −0.013176494355614299。此负结果必须保持。原 hard recursive NDU 0.7469696068324795 与 static CE 属于不同目标，不能把二者差写成同一效用口径的训练胜负。比较 Direct 与 joint external CE 时应使用同一 raw law、费用和硬终端；平滑代理及递归目标另列。

同时更新 11 块得到的整体改善不能因果拆解为 routing 或某个 generator 的贡献。本次独立 Direct 有助于回答 generator-only 一步是否更合算，但即使 Direct 获胜也不能证明所有动态策略永远无用。

## 五、前瞻评估的实际边界

目前 N7 I/O 资格保留的 freeze 是原 B2 `a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9`。joint-after 与未来 Direct-after 不能静默填入该旧 MODEL_FREEZE。若要对新两候选做前瞻比较，应在任何目标释放前明确冻结两候选原词、训练协议、可部署的固定 mask/visible policy、fee 与评分代码，再完成对应 target-free G 和独立 R。原 28 个 embeddings 可同字复用，无理由重新编码。

七个视频只来自 P17 与 P37 两个参与者。参与者聚类单位和既有 exposure 史仍保留；不能把七窗口当成七独立参与者。新 mask15 设计是在已曝光开发历史下确定的，不能反称事前完全未受这些历史结果启发。

## 六、当前实际状态

在此次受限公开文件名快照里，没有独立 Direct actual 的已保存结果；作者明确其 `ndu_independent_direct_once_v1` 尚在写源码，本代理没有读半写文件。该观察不排除其他远端工作，本代理没有作全局任务 inventory 或 H 查询。若有新实际出现，必须先核其起点/源/normal，不重复启动相同任务。

已向作者集中发送每行费用与 posterior、8+3 活跃容量、旧16菜单非独立训练的接口条件。待完整冻结 MF/normal 合同到达后再进行源 peer；此报告不替代那次审阅，也不授权运行。
