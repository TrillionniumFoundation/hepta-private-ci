# Direct HCSN event stem 独立审计：恢复版

## 审计对象、证据与结论

本报告恢复了先前主机切换前尚未发布的独立审计结论，并对固定 commit `9f30703313a5e8f9f50860792524c18e8f3fc642` 重新读取源码、计算 SHA256、重算参数量和数学上界、执行小型独立 NumPy 反例。这是有来源约束的重新审计，不声称恢复了原未发布文件的逐字节内容。

结论是：当前实现确实定义了具有 HCSN 事件流状态、输入条件速率、真实 dense 张量消费和 CPU 解析赋权路径的数值 event stem。它可以作为进一步研究的有界状态计算组件。参数量、接口族名称、数值一致性和有限锚点编辑通过，均不足以证明具备语言、知识、NDU、校准或通用 foundation 能力。

固定源路径：

- [program.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f30703313a5e8f9f50860792524c18e8f3fc642/tools/hcsn/direct_stem_20261227/program.py)：完整解析参数赋值和契约。
- [consumer.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f30703313a5e8f9f50860792524c18e8f3fc642/tools/hcsn/direct_stem_20261227/consumer.py)：CPU 完整赋值、读取验证和端口检查。
- [upstream/model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f30703313a5e8f9f50860792524c18e8f3fc642/tools/hcsn/direct_stem_20261227/upstream/model.py) 与 [config.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f30703313a5e8f9f50860792524c18e8f3fc642/tools/hcsn/direct_stem_20261227/upstream/config.py)：实际 HCSN 递推、scan 和模块布局。
- [qualify.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f30703313a5e8f9f50860792524c18e8f3fc642/tools/hcsn/direct_stem_20261227/qualify.py)、[qualification_helpers.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f30703313a5e8f9f50860792524c18e8f3fc642/tools/hcsn/direct_stem_20261227/qualification_helpers.py)、[qualification_reference.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f30703313a5e8f9f50860792524c18e8f3fc642/tools/hcsn/direct_stem_20261227/qualification_reference.py)：冻结功能验证和独立参考。
- [head_patch.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f30703313a5e8f9f50860792524c18e8f3fc642/tools/hcsn/direct_stem_20261227/head_patch.py) 与 [qualification_protocol.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9f30703313a5e8f9f50860792524c18e8f3fc642/tools/hcsn/direct_stem_20261227/qualification_protocol.json)：头编辑身份、有限保护范围和验收边界。

完整文件 SHA256、重跑环境、参数量、反例数值和冻结输入一致性保存在 `INDEPENDENT_REVIEW_EVIDENCE.json`。核心 program SHA256 为 `3561face7e8c69e268644b49630a9be29f78e08be2c00c01da5627823ba7a562`，consumer 为 `a8cc904e3520a1fffb47b15395ff68b2b6f5d1c5a0456cd61110fe530455a0db`。

主任务报告三档 v1 全量 GPU 功能运行已成功。本恢复审计没有重新运行 GPU，也没有用本地小型测试代替三档结果。本次按固定 commit 查询时 `remote_evidence/qualification` 尚不在该 commit 的目录清单中，因此三档 raw 的独立重取验证由主任务最终发布证据补齐；本报告不捏造这部分已读取证据。

## 1. 实际架构与参数量

输入为 F32 `[batch,time,32]`，坐标限制在 `[-1,1]`。每层有 drive、time、gate、out 四个 dense Linear；每个状态坐标包含 boundary `b` 和 ready `a`。七个头输出各 4 维的原始数值 probe。输入投影、所有 body 矩阵和输出头确实出现在消费路径中。

独立总数为：

\[
N=4LD(D+1)+61D+28,\quad T=8L+16,\quad S=4L+8.
\]

其中 L 为层数、D 为宽度，T 为参数张量数，S 为 Linear 消费点数。

| 档位 | L | D | F32 参数标量 | 参数张量 | Linear 消费点 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.1B | 24 | 1,024 | 100,824,092 | 208 | 104 |
| 0.5B | 30 | 2,048 | 503,687,196 | 256 | 128 |
| 1B | 38 | 2,560 | 996,692,508 | 320 | 160 |

这些数值是实际声明的 dense 参数规模，不是 padding 预算。验收还从载入的 `named_parameters` 独立求和，并用 hooks 检查完整 forward 消费所有 Linear。这里的“全部消费”属于结构证据，不能推导每个系数都编码独立有用知识。

具体反例：第一层输入落在 32 维投影 E 的列空间。RMS 预归一化只乘标量，仍在此空间。对于第一层 drive/time/gate 中任一矩阵，满足 `ΔW E=0` 的扰动不改变实数模型在任何合法输入下的预激活。三矩阵合计存在 `3D(D−32)` 个此类线性方向，三档分别为 3,047,424、12,386,304、19,415,040。独立 64 维 DCT 见证写入证据文件。浮点运算下的逐位不变性需另行检查；本反例针对实数模型的可辨识维度。

库存检查使用互异 `data_ptr()` 起点，而非任意存储区间的完整不相交证明。固定实现为独立 Linear，源码未发现故意共享 storage；仍应如实限定检查名称的含义。

## 2. HCSN 数学来源和边界

当前 specialization 将同层速率限定为依赖该层输入，不依赖该层前一时刻 boundary。这使每个 token 区间的冻结速率流成为三角仿射映射，可做顺序递推和结合式 scan。它不等同于旧 MovingImplicit 的 x/v/b 反馈，也不能直接继承其他 Brownian/QVI 或原生 HIA 分支的性能证据。

其连续状态流可写为：

\[
\dot a=\tfrac12-(\tfrac12+\mathrm{hit})a,
\qquad
\dot b=\tfrac34\left[\frac{3\,\mathrm{call}+9\,\mathrm{put}+4a\,\mathrm{hit}}{16}-b\right].
\]

Call/Put/Hit 经过端点裁剪限制在 `[0,1]`；初态在 `[0,1]^2` 时，边界处向量场指向内部，实数连续流保持该区间。物理边界 `6(b−.375)` 位于 `[-2.25,3.75]`，乘 sigmoid gate 后绝对值至多 3.75。模型用闭式冻结速率映射计算，独立参考使用标量通道式和固定 512 子步 RK4 验证小块；不能把这一独立参考描述成原模型在运行 RK4。

参数赋值采用正交 DCT-II synthesis 基：输入投影为 `sqrt(D)/8 * C[:, :32]`；drive 为 `.25` 倍置换基，time/gate 为 `.125` 倍置换基，out 为 `.001 Cᵀ`；bias 是明示的 sin/logit/cos 公式。默认残差比例为 `1/sqrt(L)`。理想实数上界为：

\[
\|h\|_\infty\le\sqrt{32}+.00375\sqrt{LD}.
\]

三档分别约 6.244732、6.586370、6.826470。验收从实际 F32 系数另算逐行 L1 上界，再单列实际执行的浮点误差和状态区间门槛；没有用理想实数证明代替实际 F32 验证。

time bias 单独给出的时长范围约 0.075 至 0.9，实际 time 矩阵还依赖输入，因此完整时长契约是 config 的 0.05 至 1 开区间；单位为模型时间，不能写成物理秒。近重根处使用 `exprel` 的三次截断级数处理数值消去，因此机器实现仍须独立浮点验证，不能仅凭闭式方程宣称机器运算精确。

## 3. CPU 赋权与 GPU 角色

program 直接求已声明公式并写 F32 切片，不调用模型 forward、损失、优化器、反向传播或数据标签。模型权重值不由随机初始化提供。consumer 先在 meta device 创建形状，经 `to_empty(cpu)` 分配，再用经过工件验证的所有系数覆盖。函数仅在累计赋值数与 manifest 参数数一致后返回，且检查 CPU RNG 未变、F32/CPU/无梯度约束。

meta Linear 构造可能调用初始化例程的符号路径，但 meta 没有实际随机权重存储；不能把该路径等同于保留随机数值。一个测试 fixture 中普通 CPU Linear 后置零的做法属于测试夹具，不是正式权重构造路线，也不应拿其构造方式证明正式路线。

GPU 只用于后续评估：首先 CPU 全 forward 获得锚点，CPU NumPy 求头编辑并保存，然后才首次转 GPU；编辑安装和回滚都先转回 CPU、检查并赋值，再转到设备做只读 forward。头编辑使用实际 CPU 激活与人为规定的 `.03125` 位移，是有限约束下的闭式数值编辑；它没有生成开放世界语义知识。

源哈希、严格 metadata、工件字节验证和 CPU 完整赋值能约束当前载入路径。它们不构成不可伪造的历史证明；重写整个工件及 metadata 的行为仍需要受控发布和来源记录治理，不能把普通 checksum 当成权重产生历史的认证。

## 4. 七个头的实际含义

头名 PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN 是接口族名。具体输出仍是输入坐标的四种线性 probe 加有界递归扰动。理想投影满足 `head * E = P`，probe 最大理想误差界为 `.03 sqrt(L) sqrt(.625)`，三档约 `.11619/.12990/.14620`。

这能检验数值编码与状态进入输出，不能证明感知正确、预测有效、概率校准、动作优于零动作或具备学习能力。该 `[B,T,32]` 端口也不是完整 HIA event ABI。HIA 的类型、单位、证据来源、缺失值、generation、状态 admission、工具调用和领域目标仍需显式连接与独立任务验收。

## 5. 头编辑保护的精确范围

编辑在增广 bias 坐标中投影：旧锚点行空间为 A，新键 k 在其正交补的残差为 r，头行更新为 `δ r/(kᵀr)`。保护旧锚点张成的空间；保存 F32 后重新检查旧锚点残差和目标位移。实际完整 forward 还检查其他头、hidden、state 和该头其他行不变，冷载入和显式回滚检验字节及输出。

它不保护所有未列出的输入。本次独立 5 维见证中，两旧锚点位移约 `3.47e-18/2.63e-18`，新键位移精确 `.03125`，一个未保护键改变 `.0078125`。这是正常作用域，不应包装成无遗忘全域保障。

协议名 `head_feasibility_residual_norm_minimum=1e-10` 实际代码比较的是分母 `kᵀr`，理想等于 `||r||²`，所以相应范数门槛约 `1e-5`。这是文案量纲问题，历史 v1 容差不应偷偷改动。

head_patch 绑定 parent manifest、协议、source pins、数组 checksum 和当前头字节；只允许 CPU 安装。回滚是研究环境显式回退，不能等同生产单调版本 admission 或跨租户的安全编辑机制。

## 6. v1 报告机制的具体问题

| ID | 问题 | 影响和处理 |
| --- | --- | --- |
| R1 | `cpu_vs_requested_device` 不在 `checks` 聚合内 | 协议意图是跨 profile 诊断；未来明确标签，现有数值 gates 不变。 |
| R2 | NPZ 只在主 try 成功尾部写 | 异常后已积累 raw 会漏存；新 helper 独立测试，v2 接入提案统一收尾。 |
| R3 | 最终 JSON `allow_nan=False`，原 `json_value` 不处理 NaN/Inf | 非有限测量可能阻止最终失败报告写入；新 helper 用显式标签并保持 raw 位模式。 |

R2/R3 是真实可修的失败证据缺口，但不能据此否定已经成功且完整保存的 v1 运行。本次追加 helper 的 12 项故障测试全部通过，提案对固定源码 `git apply --check` 通过，所有数值 gate 和核心评估调用的 AST 不变。补丁未应用到历史 v1，GPU 没有重跑。详见 `FAILURE_RECORDING_V2.md` 和对应 JSON。

## 7. 可支持的优势与尚未支持的结论

已支持的结构性优势是：有界并可解释的 b/ready 状态、流式递推的 `O(LD)` 状态、冻结速率下可组合的仿射 scan、CPU 可审计的直接赋值、局部头编辑和明确恢复身份。批量输出及并行 scan 的临时内存仍随序列长度增长，当前便携 parallel 实现是 `O(T log T)`，也没有据此证明硬件吞吐优势。输入条件化的限制使实现可以验证这些性质，同时限定了能够表达的反馈机制。

仍未建立：大规模系数优于紧凑解析实现、HIA 语义 grounding、外部任务收益、跨任务迁移、长时分布外稳定性、NDU 增益和通用 foundation 能力。此前 compact/控制任务的负结果应继续保留，不能用本轮数值一致性通过覆盖。下一步评价需要冻结、独立、具备外部效用的 Hepta 任务、明确来源的直接知识安装和相同输入/预算下的简单基线；不能仅验证编译器自身公式。
