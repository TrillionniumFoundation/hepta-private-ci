# 动作条件控制变量：根审修正后的方案 v2

本文件替代实现草案 v1；原 `05f26271...` 文档与首个未运行 critic 草稿完整保留在 `provenance/design_v1/`。截至本版本，未派发任何新研究科学请求。

## 1. 残差参数化与严格零 head 嵌入

原实际 action score 系数继续准确拆分为：

```
F_raw  = canonical_text_RB_risk + 0.05 * supervised_anchor
b      = 本 batch 请求之前冻结的历史 canonical risk 均值
F_used = F_raw - b
q_psi  = 独立 critic(features, b)
Q_raw  = b + q_psi
c_used = q_psi.detach()
delta  = sum_legal(p * c_used) - c_used[A] * log_p_A
```

critic 的 MSE 标签改为本 batch 的 `F_used`。原始 `F_raw`、事前 `b`、`F_used`、`q_psi` 和 `Q_raw` 均逐节点保存，禁止混淆 raw/used。在原 media-CV 完整 loss 上增加 `lambda_action * (delta - delta.detach())`，括号先形成精确零数值项；每条 episode 求和所有实际随机动作节点，最后对五条 episode 取平均。critic 输入只追加一个允许的事前标量 `b`，共 12,121 维；七输出线性参数总数 84,854。输入仍 `tanh(x)/sqrt(12121)`，全零初始化，Adam `1e-3`、clip5、每完整 batch 一次实际节点 MSE 更新。无动作节点则无 critic optimizer step。

当 `lambda_action=0`，或冻结 `q_psi` 的全部合法分量精确为零时，直接返回原 loss 图。因而零 head 在**任意已冻结 b**下嵌入原 media-CV，不仅限于首个 batch。actor 的 live encoder/state/features 路径继续保留；仅 critic 输出停止梯度。旧模型的两个 critic 仍被冻结；新独立 critic 在原模型更新之后才用本 batch 的 detached 节点监督拟合，供下一 batch 使用。

## 2. 新数值核与显式执行所有者

继承 d78 的全部 111 原文件，仅作不可变 provenance。先逐 SHA 核对 d78 的旧 kernel/helper 与已真实通过资格的 `2b2be...` logmass 数值核所依赖版本。新核不覆盖原 `sampled_hepta_torch_v3.py`，也不通过修改模块变量、hook 或 monkeypatch 注入。

新增明确版本的 core、model/state、execution snapshot、runtime、replay 与 loss-owner 模块。它们绑定新 logmass 核及原逐字节 helper；保留原预算/observer/媒体/RNG/参数形状与单步数学，显式改变源身份和执行 schema。新 snapshot 严格检查真实类型、模块结构、无 hook、原参数/buffer inventory 和新源码 pins。新 replay 记录每个原随机动作前的 live features/合法完整 log probabilities/所选动作/冻结 critic 输出；其 action/kernel score 清单必须完整对应原逻辑合同。

不能把新核计算重新标为旧 d78 资格，也不能再次使用已知 `S=1` 舍入即拒绝的旧路径。旧 packet 仅经过明确的权重导入：验证原 packet SHA、完整 config 与 tensor SHA，严格载入新构造模型；新 model/core/profile 身份单独记录。不会因 packet 张量相同就宣称跨 runtime 或跨数值所有者等价。

## 3. 首次资格仍为 64 实际请求

全部 4 initial + 8 历史 media-CV endpoint 仅用于本次数值/接线资格，不作为跨 runtime 的正式效益控制。新 namespace、两个固定 context、owned seeds、24 组全 named-gradient 和所有负控 coverage 沿 v1 的预声明人口保留，64 请求总数不变：

| 资格部分 | 计数 | 科学边界 |
| --- | ---: | --- |
| 12 endpoints × 2 contexts | 24 actual requests / 96 media | 新 logmass executor 的真实轨迹；新 reference replay 与捕获版 replay 比较，不调用旧不兼容 schema 来充数 |
| 同 24 初始 live 状态、所有合法动作 | 0 额外请求 | 完整命名梯度的参考、精确有限动作 CV、零均值修正、错误省补回、错误 detach；固定非零 probe，不训练端点 |
| 4 initial × 2 updates × 5 budgets | 40 actual requests / 160 media | 每个资格 run 的固定动作 CV 系数时序 `[0,1]`，明确是资格专用，不导出成正式 endpoint；覆盖真实零λ更新、事后 critic 拟合、下一 batch 非零 CV 与严格双 optimizer checkpoint |
| 合计 | **64 requests / 256 media** | 8 资格模型 optimizer updates，0 正式 TRAIN/TEST；实际 core 数完整观测 |

另对每个资格 batch 的 frozen baseline 做零 head/零λ全图 parity，包括 `b != 0`；不额外发请求。完整 raw gradient 上界约 896 MiB，其余 checkpoint/media/压缩包另计；不会为压缩体积丢参数或失败。正确恒等式保持 abs `2e-11` / rel `2e-10`，负控极小差只作 coverage，绝不改变 seed/模型。资格比较的 reference 也使用同一新数值核与执行所有者。

## 4. 正式研究改为同 source/runtime 成对重训

原 8 个 ROG media-CV endpoint 不再作为 primary 唯一控制。新增两臂：

- `joint_media_cv_action0_anchor`：media-CV λ=1，action-CV λ=0。
- `joint_media_cv_action1_anchor`：media-CV λ=1，action-CV λ=1。

每臂 4 原祖先 × 同两个既定训练 replicate；每个端点 32 updates × 5 budgets。两臂从相同 pinned 原祖先权重开始，逐 case 共用 TRAIN 来源与 owned streams；保持独立新 run 身份、原模型/history/独立 critic/optimizer。两臂都按同一事后规则拟合辅助 critic，只有其零值梯度修正开关不同。这样能够区分训练算法，而不将跨版本数值核、跨 runtime 或不同 critic 拟合时序混入主比较。

保持 actor `1e-3`、generator `1e-5`、Adam 和分别 clip5，目标 `M + .05A` 不变。source/runtime 必须完全相同；采用合格的 Colab profile 时两臂均在该 profile 训练与评估，不能用旧 ROG 结果补缺失控制。

| 完整新人口 | 公式 | 请求数 |
| --- | --- | ---: |
| TRAIN | 2 arms × 4 ancestors × 2 replicates × 32 updates × 5 budgets | 2,560 |
| 模型 registry | 4 initial + 16 new complete endpoints | 20 models |
| fresh SELECTION | 20 × 49 fixed candidates × 8 sources × 2 draws | 15,680 |
| fresh TEST | 20 × 16 sources × 4 draws × 5 budgets × 4 policies | 25,600 |
| 正式总计 | TRAIN + SELECTION + TEST | **43,840** |

SELECTION 在 budget190 完整执行库，然后为五档预算冻结 100 个 affordable choice；TEST 真正在每档预算执行所选 schedule。primary 是八组同祖先/replicate action1−action0，另完整报告每模型 dynamic−selected-fixed/STOP；greedy 描述性。20 模型、两 seed、所有失败、裁剪、critic 学习轨迹及费用完整保留。原 44 模型研究只作明确标注的历史外部对照，不拼接成此次确认人口。

正式协议先冻结新 SELECTION/TEST namespace、2,000 次来源簇 bootstrap 的新 seed 与完整顺序，再观察结果；16 来源区间仍不覆盖训练 seed 不确定性。新 critic 是训练用，不改变部署七动作概率法；若未来接 coalescer，有效 law 和对应 log score 另立 profile。

## 5. 执行与开放门槛

已收到唯一 runtime dispatcher 对现有 owned qiqian Colab provision 的正常连续 job 通道核验；新源码与数值环境仍需本研究完整资格，不继承别的 study 的身份。科学 job 串行、每 job≤600秒、未知 attempt 先调和、不重复请求。计划保留按完整 run/明确 checkpoint prefix 拆分的接口，是否需分片由实际资格计时与正式协议决定，不能把恢复文件称作尚未实现的自动续跑。

下一步：冻结 logmass helper 一致性与显式新所有者源码；完成 residual critic/loss/checkpoint；根审和实际 64 请求资格；之后才准入正式两臂。当前不得把这份设计、纯 AST/格式检查或旧 kernel 资格写成新训练通过。
