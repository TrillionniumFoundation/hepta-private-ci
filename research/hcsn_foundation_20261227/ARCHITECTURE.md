# HCSN 直接赋权干细胞：当前主架构

日期：2026-12-27，America/New_York。

## 1. 主架构与不同实验族

当前主候选采用已有 **输入条件化、两状态 phase-type renewal HCSNStem**，源为 research/hcsn-rsi-stem-20261227-49878@143a05e75e0c2bc3bb2b7d23196316dff5968eb0。本轮保留真实输入投影、每层 drive/time/gate/out 四个稠密矩阵、共享隐状态和 renewal scan，重新直接赋予全部权重，设置七个四维数值头。

选择依据是该实现已有完整事件消费者、共享 latent 和角色头；这属于工程优先选择，没有证明对所有任务全局最优。已有数据驱动三档模型与本轮纯赋权工件分别记录。见 [BRANCH_FOLLOWUP.md](BRANCH_FOLLOWUP.md)。

三状态 (x,v,b) MovingImplicit 是解析控制/HIA 数值组件。四输入大格点场、1,438 参数紧凑场、稀疏残差和预算控制属于此组件，不能替代当前稠密事件骨干。原实验及负结果保留于 [RESULTS.md](RESULTS.md)、[COMPACT_CANDIDATE.md](COMPACT_CANDIDATE.md) 和 [BUDGET_CONTROLLER_RESULTS.md](BUDGET_CONTROLLER_RESULTS.md)。

## 2. 两状态事件计算

输入是 [batch,time,32] Float32 数值事件，坐标在 [-1,1]。每层对隐藏输入作无参数 RMS 归一化，计算 drive、duration、gate。每个隐藏坐标保存 boundary b 与 ready a：

\[
\dot a=\tfrac12-(\tfrac12+\mathrm{Hit})a,\qquad
\dot b=\tfrac34\left(\frac{3\mathrm{Call}+9\mathrm{Put}+4a\mathrm{Hit}}{16}-b\right).
\]

同层速率由输入决定，不反馈同层前一 boundary，因此具有三角仿射更新：

\[
b^+=d_b b+g a+r_b,\qquad a^+=d_a a+r_a.
\]

near-equal-rate 分支使用稳定级数，实际浮点执行仍有误差。时间间隔在 (0.05,1)，单位是模型时间。边界特征 6(b-.375) 经 gate、out 与 1/sqrt(L) 残差尺度进入共享隐状态。

每条流式序列有 2LD 个状态标量。三档分别为 49,152、122,880、194,560，F32 纯载荷约 .197、.492、.778 MB。有限状态不保证任意历史无损记忆。当前矩阵仍为稠密执行，事件模型名称不自动产生稀疏计算收益。

## 3. 实际赋权与规模

| 标签 | 层数×宽度 | 参数张量 | 实际参数 | 实际 NPY 字节 |
|---|---:|---:|---:|---:|
| 0.1B | 24×1024 | 208 | 100,824,092 | 403,322,992 |
| 0.5B | 30×2048 | 256 | 503,687,196 | 2,014,812,272 |
| 1B | 38×2560 | 320 | 996,692,508 | 3,986,869,360 |

总数 4LD(D+1)+61D+28，零 buffers。NPY 字节包含头部、不含 manifest。非零参数为 100,798,464、503,623,680、996,436,992。所有真实矩阵和偏置均被完整前向调用。

构造采用正交 DCT、固定排列/缩放和解析偏置。输入投影为 sqrt(D)/8*C[:,:32]，drive/time/gate 缩放 .25/.125/.125，out 为 .001*C.T，头由输入投影左逆及显式坐标探针构造。详见 [DESIGN_AND_PROVENANCE.md](direct_stem/DESIGN_AND_PROVENANCE.md)。

隔离 CPU 构造进程未导入 Torch，模型前向、优化器、标签拟合与 GPU 调用均为零。加载器使用 meta 布局、CPU 分配和逐参数覆盖，核对完整字节、赋值计数及 CPU RNG 未变。GPU 仅测试已构造的权重和 CPU 编辑。见[构造收据](direct_stem/construction_receipt.json)。

参数由紧凑程序展开，数量不是独立知识数。在对应的实数计算模型中，第一层输入只有 32 维列空间，前三个输入矩阵至少有 3D(D-32) 个联合不可辨识方向；浮点舍入下的逐位不变性需另外检查。这与单个系数是否被 GEMM 读取不同。

## 4. 分化头与实际 Cell 合同

| 家族 | 当前角色 | 系统需要 |
|---|---|---|
| PERC | Representation | 来源绑定的表征、缺失性 |
| MEM | MemoryRead | 状态、持久记忆查询 |
| PRED | Predictor | 预测分布和校准 |
| CTRL | Value、Decision、Planner、Router | 根 NDU、预算、排序、路由 |
| VERIFY | Evaluator | 独立验收、约束、拒绝 |
| ACT | ActionProposal | 有类型候选动作 |
| LEARN | Plasticity | 编辑、保留性、代际切换 |

Communication 是第十一种 runtime role 的跨家族合同。**本轮七个头仍是四维数值探针，名称不等于上述任务能力。** 原始文本/声音/图像编码与真实角色语义必须另行实现。

Cell V1 输入上限 512，drive/prediction 各 1..256 个 Q24 值；宽 latent 需要身份绑定投影或新接口。PFT V1 只有 2..16 owners、每 owner 一分片且最多 64 MiB，完整 F32 上限 268,435,456 参数。研究 chunked V2 不代表生产 owner 已接受。见 [CELL_REQUIREMENTS.md](CELL_REQUIREMENTS.md) 和 [CROSS_REPOSITORY_SCOPE.md](CROSS_REPOSITORY_SCOPE.md)。

## 5. 已证明和已测边界

合法初态 a,b∈[0,1] 保持在该盒内，6(b-.375)∈[-2.25,3.75]。理想 DCT 权重有：

\[
\|h_L\|_\infty\le\sqrt{32}+0.00375\sqrt{LD}.
\]

三档理想界 6.244732、6.586370、6.826470；从实际 F32 矩阵独立重算行范数的实数界为 6.190789、6.534052、6.774346。硬件舍入另作有限测试，容差不是全域浮点定理。

三档各通过 18 项冻结功能检查，涵盖真实调用、独立 RK4 小块参考、数值界、顺序/并行/流式一致、因果性、历史作用、编辑与回滚。另列的 CPU/GPU 诊断也通过。输入为四条各六事件序列及附加变换，未测语言、多模态、通用任务质量。报告见 [qualification](direct_stem/remote_evidence/qualification)。

v1 冷加载/回滚比较来自相同默认初态的重放。新增 [session v1.2](direct_stem/local_session_v1/README.md) 在当前 reporting v2 源栈上用真实未编辑 0.1B 进行了三个独立 CPU 进程的 3+4 事件保存/续算：hidden、七个 heads 和最终 b/ready 原始字节一致，十项身份拒绝及 16 项单元测试通过。它覆盖同机同 profile 本地 continuation；生产 owner fencing、跨代迁移、编辑后头和其他尺度仍按各自合同验收。

## 6. 真实编辑、PFT 和 HIA

CPU 对 ACT 头执行有限锚点保护编辑：偏置增广后，令 r 为新 key 在保护行空间正交补中的分量，赋值 Δw=δr/(kᵀr)。两个旧 key 受保护，新 key 的声明变化为 +.03125。F32 量化后先复核，再保存新旧头。GPU 完整消费者的实际增量为 .031251252、.031249166、.031250417，保护锚点最大变化≤1.20e-7；其他头/隐藏状态保持，恢复原头后默认初态重放逐值一致。未见 key 不在有限保护空间的保证范围内。

PFT 在这里区分推理时间与编辑时间，明确状态、可控参数、保护边界、可达性、选择准则和完整成本。它没有给出任意输入输出唯一决定十亿语义权重的定理。论文中的 data context、optimizer/edit memory、field closure 和 value transfer 条件仍需满足。见 [HCSN_PFT_AUDIT.md](HCSN_PFT_AUDIT.md)。

HIA 分别承担数值核的真实执行。三状态插值/完整 phase 的证据不能转给两状态事件模型。两状态仿射核使用独立 bounded Q24 profile；矩阵、channel/指数、RMS、gate、头和大工件加载仍需完整接通。参数、encoder、preprocessing、projection、状态、Core/机器码、profile、generation 必须共同绑定。

当前 [两状态原生核](hia_renewal/README.md) 的 13,800 字节 ELF 已执行 268 个服务案例和 6,144 步独立长轨迹；native 与任意精度整数参考完全一致，对 Float64 递推的最大状态差约 1.34e-6。同一真实物理系数序列的 Q24 统一状态误差界为 8.69235e-6，未包含任意外部系数准备误差。Float32 原始行和舍入预算显式声明，量化后仍执行精确整数 guards。最新资格脚本显式检查并拒绝优化模式和已有输出目录，历史结果和首个失败保留。

## 7. 质量与下一验收

辅助数值控制器的新 324 参数解析编辑将新 cohort 平均成本从 .197174 降至 .168091；零动作为 .168976。相对零动作只有 4 胜/12 负，全部反转、切换、斜坡场景失败。原始结果及 80 条轨迹完整保留；这项改善不能转为事件模型语义质量。

后续验收需要真实输入/角色语义、可寻址长期记忆、独立旧新任务与同预算基线、完整费用的根 NDU 反馈、owner 实际采用及下一次使用、整条 HIA 执行。当前模型准确状态是**直接赋权且经过功能资格的事件骨干候选**。
