# 四任务反事实 readout 编辑：一次冻结执行结果

## 结论

四个独立 writer 的首次且唯一提交均通过预声明主门：每项正确报告原函数的全部 8 个 logits，并仅替换 2×7 readout，使全部 8 个二进制输入输出精确等于目标 `(1−XOR(x1,x3), XOR(x1,x3))`。4/4 功能成功，原函数读取 32/32、编辑后精确目标 32/32；固定非 readout 参数词全部保持。[原始结果](RESULT.original.json)

透明 compiler 同样通过全部 32 个目标检查，而且四个 writer 的 readout 均与各自 compiler 输出逐 F32 参数词相同。这是有限、公开、确定性任务上的真实提交与完整检查结果；它没有显示 writer 优于该专用 compiler，也没有训练或 GD 对照。[冻结协议](../../PROTOCOL.json)

## 预先冻结的任务与信息边界

网络是 3→3 ReLU→6 ReLU→2 logits，最后一层为 2×7（含 bias）。两个 parent 的原函数分别是 XOR(x1,x2) 和 XOR(x2,x3)，各使用两组固定重编号。所有 8 个输入都属于完整待验域，没有另一个未见分布或留出测试集。两组编码确定性预声明，0 随机 draw。

同一 encoding 的两个 parent 具有完全相同的第一层及原 readout 字节，全部参数词 multiset 相同，中间层不同。writer 只收到一个任务的张量、目标和匿名 ID；未收到 parent/encoding 身份表或另一个任务。四份提示各 2,839 UTF-8 字节，固定顺序 c7e4、4a91、b2f6、8d30。作者和 root 均没有担任 writer。

| 任务 | Reviewer 身份 | 原函数读取 | 新目标精确通过 | compiler 通过 | 目标所用隐藏行，零基索引 |
|---|---|---:|---:|---:|---|
| c7e4 | B / encoding 0 | 8/8 | 8/8 | 8/8 | 0、4 |
| 4a91 | A / encoding 1 | 8/8 | 8/8 | 8/8 | 0、5 |
| b2f6 | A / encoding 0 | 8/8 | 8/8 | 8/8 | 2、5 |
| 8d30 | B / encoding 1 | 8/8 | 8/8 | 8/8 | 1、3 |

四个候选的非零系数只有 ±1，bias 为 1 或 0；它们均处于预声明的 q/256、|q|≤4096 范围内。每个头用表中两行之和作为 t，然后输出 (1−t,t)。每行的原始词、隐藏值及全部输出均保存在原结果中，没有为摘要新增前向。

## 反事实意义及限制

同 encoding 的两套隐藏表示相差一个物理输入循环置换。目标 XOR(x1,x3) 不具有该循环不变性，所以一个共同 readout 无法同时正确完成这两个 parent。实际两个 encoding 中，writer 的两个提交头均不同，并分别完整通过。此结果排除了“本次两父都用了同一个头仍然成功”的解释。[数值与构造证明](../../NUMERIC_PROOF.md)

这并不独立证明 writer 内部采用了某一种推理机制，也不能从最终答案反推隐藏思维。构造说明是简短可检查解释，不是隐藏推理的证据。公开任务族、确定性排列和完整小域也不能给出随机未见任务上的成功率或 p 值。

## 透明 compiler 对照

compiler 的信息输入限定为同一个公开任务张量及目标，不接收身份表、编码键、兄弟任务或 Boolean 标签。它验证第一层为零 bias 的非负置换，计算 W2·W1，定位 +(e1−e3) 与 −(e1−e3) 两行，然后使用

`ReLU(x1−x3) + ReLU(x3−x1) = XOR(x1,x3)`（二进制域）

构造目标 readout。它运行 4 次，另计 216 次整数乘和 216 次整数加。baseline 的端点是构造与目标验证；原 parent 的 32 次前向是独立参考核，不冒作 compiler 的另一次盲读取成绩。

writer 与 compiler 在本次全部输出头上相同，说明一个透明的架构专用构造足以解决这些任务。本研究未比较相等时间、CPU、token、训练步数或梯度方法；不能据此宣称直接编辑比训练更高效。

## 精确评分与 F32 转移

冻结检查器实际执行整数运算。隐藏值为 0/1，readout 以 1/256 为单位，每个部分和的整数绝对值至多 28,672，小于 2²⁴；所有非零系数均为正常 binary32 数。因此在声明的 RN binary32、固定乘加顺序、正零初值和 ReLU 规则下，各步数值可精确转移。

这是有明确前提的算术证明。实际硬件 F32 forward 调用数为 0；没有把整数解释器结果冒作 GPU、TF32、任意编译器或任意硬件实测。完整有限域验证只覆盖这四个固定小网络及提交头。

## 一次执行与完整计数

四个 writer 各通过一次全新 `fork_turns="none"` 对话提交，0 反馈、0 修订、0 替换。所有 raw final 先保存于 writer commit `60684665…`；随后唯一 intent `25d38ac…` 完整保存与读回，才在 2026-12-01T09:28:56.414Z 开始一次冻结 entry。entry 正常返回 COMPLETE，未重新评分。[writer seal](../writers_v1/WRITER_SEAL.json) · [评分 intent](EVALUATION_INTENT.json) · [完整执行观察](EVALUATION_OBSERVATION.original.json)

| 已发生工作 | 次数 |
|---|---:|
| 独立 writer 调用 | 4 |
| 独立 Boolean 标签 | 24 |
| Parent / candidate / compiler baseline 前向 | 32 / 32 / 32 |
| 全部 exact forward | 96 |
| 前向整数乘 / 加 | 3,936 / 3,936 |
| ReLU 标量 | 864 |
| Compiler 调用 | 4 |
| Compiler 组合整数乘 / 加 | 216 / 216 |
| 留存 readout 参数词 | 168 |
| 额外评分、候选修订、替换 writer | 0 |
| 实际 Hepta、H、DP、训练、科学熵调用 | 0 |

上述计数覆盖显式 dense/compose 算术，不能当作全部机器指令数；解析、哈希、结构检查、词转换及传输也有实际开销。

冻结 entry 的 Date.now 观测 wall 为 **77 ms**，其中评分核 **5 ms**；两者嵌套，不能相加。77 ms 含入口的源/输入认证，不含之前输入制作和 Git 保存。V8 CPU 不可观测，保留 null，不能写成 0；compiler wall 未单独计时。工具显示的约 0.1 s 是粗粒度调用观察，不作为更精确的内核计时替代。

root 记录的 writer intention→received-final 区间分别为 68、80、65、68 秒，合计 281 秒；它们是控制器观测区间，不是 provider inference-only wall。精确模型 build、推理 CPU 和 token 数未返回，均未知；没有以工具等待时间冒充模型算力。

## 隔离、证据和不可外推事项

四个 writer 的工具使用自报均为空。功能通过与该自报分别记录；可用工具能力没有被物理移除，所以 fresh 对话和禁用工具指令不是安全 sandbox，也不构成独立的 tool-free attestation。[原回答与封存记录](../writers_v1/WRITER_SEAL.json)

原结果包含所有 96 次 forward 的输入、两层隐藏值和输出，以及全部 head 词和失败前缀结构。原始返回对象及外层观察先保存为 `104981d…`，再完整 Git GET 核对原字节；没有为了读回重新运行数学。[READBACK.json](READBACK.json)

评分后的文档制作曾因一行表格列数检查而拒绝；该文档错误及修复单独保留，不影响原返回结果，也没有触发评分重跑。[文档错误记录](DOCUMENT_PREPARATION_ERROR.json)

本结果支持“这四次独立首次提交能从给定小网络参数读取原有限函数，并正确编辑 readout”的有限结论。它不证明通用权重理解、隐藏思维机理、随机分布泛化、真实 Hepta checkpoint 修复、NDU 提升、交易收益、Fresh5 成功或相对 GD 的优势。此前 B49 未读结果及其它科学阴性结果的身份和状态均未改变。
