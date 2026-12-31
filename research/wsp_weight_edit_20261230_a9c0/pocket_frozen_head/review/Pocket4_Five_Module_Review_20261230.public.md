# Pocket4 五模块独立审阅与修复

## 结论

本次审阅发现并复现了三项实现缺陷，随后按主任务授权仅修改 `pocket_replay.py` 与 `pocket_diagnose.py`，用隔离 CPU 故障夹具验证修复。`pocket_core.py`、`pocket_optimizers.py`、`pocket_fit.py` 保持不变。旧版五文件快照、修补差异、修复前后检查结果均已保留。

本次没有新 encoder、GPU、优化器训练步骤、真实 native/HIA 调用或生产权重写入。异常测试中的 native 与参数发布器均为明确标记的测试替身；它们验证 Python 控制流，不构成新的原生编译器验收。数值检查重放已有 32 行冻结缓存，不能作为新的未来实验。

## 已闭合的实现问题

| 编号 | 严重程度 | 旧版复现 | 修复与验证 |
|---|---|---|---|
| R1 | P1 | fit 的原输入 pins 校验通过后，另一份修改了 1 个目标标签的 binding 仍被接受；diagnose 缺少完整 fit protocol/source 绑定 | 新输入 pins 必须与冻结 fit 完全相同；protocol、result、frozen selections 相互绑定；diagnose 检查源代码 pins；replay 绑定行元数据的目标及身份。修改来源的 replay 和 diagnose 均在写 selector 之前拒绝 |
| R2 | P1 | 在候选已被选择后注入预算检查异常，旧离线 selector 停在候选上 | 从候选选择开始进入 try/finally；恢复具有固定 SHA 的父权重，逐位验证原父 PRICE logits，保存每个候选的恢复收据。预算异常与候选加载异常均验证恢复成功 |
| R3 | P2 | 所有选择为 None 时，replay 因 artifacts 目录不存在失败；diagnose 对缺失 direct 方向抛 KeyError | 提前创建 artifacts；缺席候选独立处理；计数采用实际入选数；缺席或零范数方向比较返回 null 并列入 unavailable_comparisons。全 None 流程现可完成 |

正常候选拒绝路径另以原有八个入选候选检查：八份恢复收据均生成，最后 selector 是父权重，八次回滚的 PRICE logits 均逐位相同，采纳数为 0。

**回滚边界：仅离线 selector 与缓存 PRICE 输出，且限于 Python 可处理退出。没有声明 SIGKILL、断电、磁盘耗尽或生产激活的崩溃恢复保证。** 若父权重身份或恢复步骤自身失败，收据记录恢复失败，而不声明成功。

## 数值与科学口径核查

### 真实前向路径正确

已与恢复的运行时代码核对：缓存从冻结 LayerNorm 之后进入 scorer.1；第一层先做 base linear，再将嵌套 LoRA `F.linear(F.linear(x, A), B)` 加到行 0–3；随后使用 exact GELU；末层也使用 base linear 与嵌套 LoRA。未将 BA 合并运算冒充真实 F32 执行。原缓存的七个 marker 全部有效，因此当前固定 32 行不受被省略 mask 操作的影响；该事实不能推广到任意新缓存。

父权重 CPU 重放与既有记录最大绝对差为 `6.4373016357421875e-06`，子权重为 `6.198883056640625e-06`，均低于声明的 `2e-5` 容差。这是缓存头部与既有 GPU 记录的一致性检查，不是跨设备逐位一致性证明。

### scalar B、F32 预算和优化器

末层输出只有一个标量，固定 B 非零。因此在实数有效权重坐标中，改变 A 可覆盖全部 768 个方向；这里的 rank 1 本身不把方向限制为一个固定一维子空间。实际限制来自固定前层、768 坐标支持集与极小预算。候选 A 在 F32 落盘后重新计算有效权重预算，八个已选候选的层相对范数在 `0.004949998530335158` 至 `0.004950002429630653` 之间，低于 `0.005`；保守全局相对范数最大 `0.00010526322470055245`，低于 `0.0025`。

预算使用运行时同类的有效 F32 权重范数。它不把未合并 LoRA 的 F32 输出误差变成实数仿射精确保证。diagnose 明确标注 `not_a_full_F32_or_two_layer_bound`；应保留这一限制。

CE 与 logscore NDU 的解析梯度分别与 float64 autograd 比较，最大绝对差均为 `2.4424906541753444e-15`。固定半径 ridge 解是目标 logits 二次代理问题的约束解；它不能被称为原金融 NDU 的全局最优修改。PGD 的数值凸间隙也不是向外舍入的严格区间证书。

### 指标和数据角色

当前父与子权重在这 32 行上均正确 `1/32`。CPU 重放父 CE 为 `2.352706005379142`，子 CE 为 `2.350429465466698`。这支持概率损失有小幅变化，不支持准确率、交易收益或财富 NDU 提升。`financial_return_ndu_measured: false` 的口径正确。

这 32 行全部是历史暴露数据。16/8/8 的拟合、选择、回顾划分及显式 anchor 时间顺序验证，不能把最后 8 行升级为新的独立 holdout。新复放代码仍保留 `all_rows_previously_exposed`、`new_independent_future_rows: 0` 与 `production_adoption: false`。本次只验证原有行的时间及目标身份绑定，不生成新市场样本。

### 比较公平性的实际边界

直接法、Adam、PGD 使用相同 768 个有效坐标、相同半径、每族四个候选及相同选择规则；这足以支持受限冻结头部的算法对比。各梯度候选有 128 步，但整体没有按每族记录等量墙钟成本，不能据此宣称普遍算力优势。这里的 Adam 直接优化有效 delta 并使用 L2 项，并不复现生产 AdamW 在 LoRA 因子上的训练过程。历史子权重还改变第一层，属于描述性参考与层级消融，不是同数据、同计算预算的随机对照训练。

`retained_direct` 对拟合集中原正确样本使用软惩罚，选择规则比较正确数总量；二者都不等于逐样本硬保持正确。ACT 输出没有被重放，不能声称 ACT、下游策略或金融 NDU 不变。候选被全面拒绝采纳是此时正确的研究结论。

## 源码与可复查材料

公开 JSON 记录修复前后五文件完整 SHA256、各项检查结果、范围和限制。私有证据包包含旧源码快照、修补差异、检查脚本、原 fit 绑定及修复收据；原始 32 行缓存继续使用已有 Library 恢复包，不重复运行 encoder。

旧 source ZIP 的本地 Library xattrs 已补齐并验证，完整 SHA256 为 `05de381e40454823977f52a246d6e359a840e2de7b89a4ca837cd2dc2746017d`，版本 0；未重复上传。

本报告依据 `REVIEW_CHECKS.private.json`、`FIXED_CHECKS.private.json`、源码快照和恢复的真实运行时代码。公开聚合检查见同目录 `Pocket4_Five_Module_Review_20261230.public.json`。
