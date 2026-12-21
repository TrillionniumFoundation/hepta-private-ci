# 量化 actor v2 候选：独立静态审阅

## 结论与范围

五份文件已全文审阅，绑定候选清单 SHA256 `0ed7cffb5dfae9fbcfb585396a431f485401554a34ebf60fdc757b46e7d31bca`。共 643 行，三份 Python 共 454 行。未发现确定的数学、功能或协议错误，可供根代理决定冻结与分阶段发布。这仅是静态结论。

本审核只做源码阅读、SHA、AST 和公开常量计数；没有导入候选、解码或哈希模型资产、读取/哈希样本或 targets，也没有运行 prepare、oracle、HIA、模型、编译器或资格。实际源码身份、独立计数及未完成范围见 `AUDIT.json`。

## 量化与严格间隔

保存的有限 F64 参数经 Fraction 表示为精确二进制有理数。离线权重、bias 和误差计算采用无界整数/Fraction；负数 nearest-even 的向下商、非负余数和奇偶判断正确。三列共用 `Sx`、`Sw`，bias 直接在 `D=Sx*Sw` 下舍入。155 个固定候选以精确 `(max(E),sum(E),-s,-t)` 排序，没有样本参与。

误差公式 `|W|*epsilon + U*|W-A/Sw|` 成立，因为

\[
xW-\hat x\hat W=(x-\hat x)W+\hat x(W-\hat W),\qquad |\hat x|\le U.
\]

后一条件来自 U 为 0、1 或 1024、`U*Sx` 为整数且域内 nearest rounding 保持端点包围。这种展开没有遗漏交叉项。bias 精确误差单独加入；one-hot、flags 和置零列的输入量化误差为零，连续列采用 `1/(2*Sx)`。

在线正指数 `ldexp(x,s)` 最大放大幅度为 `2^38`。在已经检查的 F64 快域内，二进制向上缩放保持精确值，包括原先次正规数，随后 Python round 实现 ties-to-even。有限 r 超出 ±1024 时直接 F64；其余字段违域或非有限拒绝，未做 clipping。

`abs(c)+sum(Q*abs(A))<=2^62-1` 同时约束 bias、乘积和每个部分累积；score 差值至多 `2^63-2`。权重另检查 i64 可表示。严格阈值使用 `floor(D*(Ea+Ek))+1` 并比较 `gap>=threshold`，不会误收等号。只比较合法动作；有竞争者同分时回退，唯一合法 STOP 的空合取成立。

判据明确只针对精确实数线性 argmax。旧 F64 点积、softmax 舍入及概率首项同分语义的差异仍保留。回退 helper 的单行 dot、mask、减 max、exp/sum 和概率 argmax 顺序与冻结参考相符；后继资格还要求独立使用旧 helper 比对。

## 完整费用合同

当前决策先预留 576；第一次精修还预留下一次 576，第二次精修后不再执行 actor。初始 admission 为 `5792+576=6368`，根 T/I 责任阈值为 10144/11872。正常 actual debit 为 native 288、native+F64 576 或域外直接 F64 288。`spent_after` 使用实际费用，未用预留可释放。

组件校验 used flags 和 r 与传入账本一致：physical 为 `(B-spent)/18000`，virtual18k 为 `(18000-spent)/18000`。因此下一状态应使用真实支出，首次回退新增的 288 不被忽略。两次精修的总名义账本为 14496/14784/15072；该新菜单没有继承旧 14496 完整菜单等价结论。

实际 caller 是否在 draft 前 admission、只跑选择的 refiner、以新 spent 重建特征，以及两个精修后的强制 STOP，仍由后继单路径集成验证。当前完成的是组件前提与返回合同。

## 原生接线、失败与计时

GuardedActor 绑定 profile SHA、目标类型和 backend 的 profile 身份，并要求原生 artifact/ABI/kernel 摘要。协议明确摘要字符串本身不证明真实调用；实际 loader、ELF/导出/常量/资格闭合仍须完成。当前没有用 Python oracle 假冒 native 实现。

native 异常、非零状态、长度错误和输出越界中止，不转成正常 STOP、不回退或重试；只有正常计算但间隔不足时进入 F64。失败记录区分正常完成与 attempted/completion-unknown。原生 abort 的外层原件保存仍由后继隔离执行器负责，Python 异常处理没有被称为可捕获 abort。

`choose.total_wall_ns` 已明确从构造完成的特征进入组件开始，包含组件内检查/量化/调用/间隔/回退和记录构造；生成器、上游 feature、采样、装载与冷启动另计。分项是嵌套窗口。后继性能设计同时保留 F64 直接 masked-logit argmax 和旧 softmax 基线，本批没有速度结果。

## 权重准备与身份隔离

33 项身份包括 5 新源、8 旧 source/freeze、18 actor NPZ 和 2 training manifest。旧 active freeze 固定为 `7966f6ef...`；部署/预算/虚拟坐标与 pre 折回源码都有摘要绑定。actor 文件同时匹配旧 freeze 和 training manifest。prepare 仅解码 weight/bias 共 36 数组，不依赖标准化参数或样本。

v2 复核新 SOURCE_FREEZE 自身前后 SHA；prepare 主体失败后尝试保留末次身份或读取错误，成功 manifest 记录实际 Python/NumPy 版本及 profile 身份。输出使用新文件/目录；早期入口失败或整个进程强制终止由外层真实回执表达。

本审核没有重新核验 20 个参数资产的实际字节；该步骤留给已声明的 identity freeze/prepare。旧 freeze 中的数据摘要被读取，不等于访问对应数据。

## 计数与后继门

整数箱向量每 profile 为 `1+2+96*2+2=197`，18 个共 3546 次预定正常调用。它们是算术箱向量，不冒充全部生成器可达语义状态。

生成器资格预定 `18*2*2*15=1080` 个请求；四个低于 6368 的预算给出 288 个 draft 前拒绝，剩余 792 条实际路径。这些是预声明数量，尚非结果。独立 F64 shadow、整数及 Fraction oracle 的额外计算另列，不混成部署快路费用。

仍需实际 18-profile 准备、真实常量 HIA codegen/build、profile/kernel/loader 身份闭合、ABI/整数输出资格、单路径与逐调用 numeric/ledger 资格。本文没有替代这些门，也没有声称旧 F64 全域等价、NDU 收益或性能改善。
