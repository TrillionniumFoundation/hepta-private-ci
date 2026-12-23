# State-flag 三源 V2 独立静态审阅

## 结论与时序

已全文阅读当前 kernel（251 行）、IO（103 行）和 runner（181 行），并做三个 AST 解析；未发现确定的功能阻塞。此结论仅覆盖附表所列字节。V1 的证据接口问题与原稿由作者保留，V2 的修复不等于候选已执行通过。

本次没有导入候选、Torch 或 NumPy，没有打开 NPZ 数组、构造模型、生成路径、执行 forward、采样、求梯度或训练。完整三源读取/AST 的实际工具退出为 `9a7d87 / 0`；原 model 与 checkpoint writer 的只读对照为 `6bc0e0 / 0` 和 `1013f8 / 0`。一次附带路径检索因不存在的 `training_state.py` 返回 2；已仅转向实际存在的 `selected_state.py`，不涉及科学执行或隐藏重试。

## 已核对的具体关系

1. 修改限定在 `alpha[90, I]` 与 `beta[I]`；每个候选先恢复旧参数，零编辑及未编辑位置按 int64 位视图检查。入口要求 no-grad 且模型全部参数 `requires_grad=False`。
2. 调用原 `action_probabilities`，额外的三组 logits 及 masked softmax 仅做逐位核对。原 actor 和额外审计分别计费。
3. callback 保存完整三组 logits/actions；物理 p0/pt/pit 保存原概率、CDF 和整数 cell counts。q 失败保存原错误及其 tensor evidence。
4. `exact_q_total` 采用共同分母 Q^4：STOP 补 Q^2；T/TI 包含初始 token、root action、text token、post-T action；I 补一个 Q，IT 包含其真实 text draw。转为 Python 整数后乘加，没有 int64 乘积溢出问题。
5. q 树仅替换物理 draw 概率，actor state 保留原 P 概率特征，符合已声明的 proposal 语义。它不是把生成状态的概率特征换成 q 的另一模型。
6. 五路线叶顺序及 coefficients 的 T/TI 两个 100 叶切片与原 model 一致。cached proposal 仅作诊断，不参与 actual P 排名。
7. 非零 c 只捕获精确命名的正概率 CDF 区间消失；候选 P 仍保存并进入 P 排名。该失败所在 batch 的 32 个 q 行均标记 unavailable，这不表示它们各自都触发了区间消失。c=0 或其他异常仍使本次运行失败。
8. CANDIDATE_VALUES 的轴是 `[33,512,8]`，route 是 `[33,512,10]`，q_valid 是 `[33,512]`。P 完整性独立检查；q 平均仅在该候选全部行可用时形成。未获得 q 接受不能反向删除 P 胜者。
9. 主选择是 512 个逐输入 CE5 的稳定求和均值，先最大 P，再按 abs(c)、c 破同值；接受需要非零 P 胜者严格改善 P 且 q 均值不降，否则保留 c=0。全部候选和负结果仍留存。
10. IO 将导出的模型命名参数逐一与 STEP600 中 `parameter::model.*` 的 F64 字节比对，且核 mean、scale、costs buffer 的原 metadata 身份；旧 Adam/critic 不被伪称参与此次零 BP 编辑。
11. 参数及 buffer 首末恢复检查覆盖成功路径。失败时保留实际 identity_after，不把异常状态记成已恢复；本任务只修改新建模型副本，不写原 checkpoint 或部署指针。

## 费用与数值边界

每个输入完整原 tree 的 body MAC 为 611872；每候选三组 actor 为 (10+100+10)×96×3=34560 MAC。每 seed 的 512 输入、33 候选共 body=313278464，actor_actual=583925760，actor_audit=583925760；三 seed 合计 4443389952。以上是按已读源码形状手算并对照 runner 常量，不是实测计数。实际返回调用数仍由运行 ledger 决定。

phase wall/CPU 只记录已完成阶段，完整 fit/run 区间覆盖未分类及失败工作；最终外层还需保存真实工具退出、完整双流、执行前来源门及所有结果成员。setup 发生在 fit 的 try 之前时只有上游失败证据，不能承诺任何失败都有本 fit 的数组快照。

Q^4 整数归一门证明声明的共享节点 cell 计数总质量为一；F64 terminal_mass 与 CE 仍按本次程序的浮点合同计算。不能将它提升为任意 batch 程序的逐位恒等或原理想 P 的严格无偏性。

## 尚待实际运行的范围

本审阅没有读取三个真实 STEP600 或数据数组，不说明输入实际通过 schema，也不说明任何 c 改善目标。未来真实运行仍须完整绑定源、runtime、三个 checkpoint/export 及旧 512 训练输入。该训练集内固定搜索不构成新 holdout、四模态结果或部署收益。
