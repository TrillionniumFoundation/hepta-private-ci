# R17：精确整数 two-norm 门的 HIA 实装与实际执行

## 结论和证据范围

本目录把固定 ridge=16、Q24 原生输出范围内的严格 two-norm 充分判据降为六个 u64 输入、一个 bool 输出的 HIA 小核。数学变换对任意两个 u128 范数成立；实际 Core 为一个函数、七个块、30 个操作。

**256 MiB 的独立资源诊断已真实完成：128 个固定输入，21 个接受、107 个拒绝；两次原生执行和两次参考 VM 执行的 512 项逐例核对全部一致。** 安装的独立 Safe Core 证明器不支持原核中的 `int.mul.checked`，因此全输入 Core 到机器码的独立降级证明仍未建立。有限执行没有替代该证明。

| 层级 | 实际结果 | 可以主张的范围 |
| --- | --- | --- |
| Core admission | proved | 安装的检查器接受精确 canonical Core；不是 HIA 全语言健全性定理 |
| Encoding check | proved | 指定后端同一实现重导得到所交付编码；不是独立语义证明 |
| Independent lowering refinement | unsupported | `E_HIA_SAFE_CORE: operation lies outside Safe Core: int.mul.checked`；没有 solver 证明结果 |
| 原 64 MiB 执行 | incorrect、工作量未完成 | 参考 VM 子进程退出 1、报告为空、零逐例观察、未观察到原生执行；没有机器码算错的反例 |
| 新 256 MiB 诊断 | unchanged、工作量完整、终止确认 | 同一二进制与同一 128-case 工作量的有限正确性验证；没有优化或速度优势主张 |

全部假设和未证明义务保留于 [execution_receipts.json](execution_receipts.json) 与 [resource_diagnostic_receipts.json](resource_diagnostic_receipts.json)。未执行 adopt，未修改后端、操作码白名单、资源许可或权限配置。

## 整数判据和证明

令 D=2^24，G 为加入 ridge 后的 Gram 矩阵，T 为 RHS，Q 为整数快照，R=DT-GQ。原 norm-bridge 文件使用相反的残差符号，但列平方范数不变。令 U_a=||R_a||²、U_b=||R_b||²、h=||x||²、m=xᵀ(Q_a-Q_b)>0。由 G≽16I 和平方三角界，

```text
2 h (U_a + U_b) < 256 m²
```

足以保证候选相对竞争类的精确 ridge 解分数仍为正。该核判定一个充分条件，不声称它是正确分类的必要条件。

原生每行 logit 须先验证在 [-8D,8D]，所以正间隔 m≤2^28；查询域为 1≤h≤128。两个 u128 范数分别拆为高、低 u64 肢，参数为 `(m,h,ua_hi,ua_lo,ub_hi,ub_lo)`。

令 z=256m²、T=floor((z-1)/(2h))。整数严格不等式精确等价于 U_a+U_b≤T。因为 T≤2^63-1，非零高肢必拒绝；其余条件精确等价于先检查 ua_lo≤T，再检查 ub_lo≤T-ua_lo。

实现先检查域和高肢，再处理 m=2^28 的分支：直接取 z-1=u64MAX，不先计算 z。其余 m<2^28 保证平方后左移八位不会丢位。减法只在 ua_lo≤T 后发生。HIA checked shift 仅检查位数；操作数无丢位来自这里独立的范围证明，详见 [PROOF.md](PROOF.md)。

零间隔、负间隔、h=0、zero-RHS 特例及 first-index tie 由上层政策分别处理；本核对 m=0 或 h=0 拒绝。六参数与真实 G/T/Q、feature/action 顺序、ridge、D、样本集合及数据哈希的绑定仍由调用方提供。

## 固定数据与本地核验

[PROTOCOL.md](PROTOCOL.md) 在实现和运行前冻结。直接任意精度整数式与模拟 u64 控制流共比较 202,233 个预声明输入，44,704 个接受、零分歧；另有 30 个非 u64 Python 输入被拒绝。分组和来源见 [results/oracle_results.json](results/oracle_results.json)。

沿用同一个 Q24 快照，没有重新拟合：原 256 个 query 的 6,656 个 winner/competitor pair 全部保留。pair 流 SHA-256 为 `20c90b8fc4e1d39fc1a1dce358b49c399af9e85653d35055beaee5673248dbba`。这是历史开发面板的兼容性核验，不是新泛化证据。

实际 HIA 工作量为冻结的 128 个不同输入，warmup=0、repetitions=1，SHA-256 为 `7f91924c4d4b069a7017c8aa0e0b85147e48b0f6d0532e9f1c3a2b9f6929ac91`。包含阈值及下一整数、m 上限、非零高肢、无效域等边界。本地 202,233 例与原生 128 例应分别计数。

## 真实资源诊断

原 64 MiB context 的参考 VM 子进程首先故障。其 stderr 仅留下 SHA-256 `1efa2021ec7f25abf51aa3d26af908d147a9090dfbc48f0be36cb2b197448702`，没有 stderr artifact，不能从摘要猜造 URI。父任务只读审核 runner 源码 Git blob `4f6ab200678533aaed7379c6d10dbba5fddeaeca`，发现子进程先设置 RLIMIT_AS，再导入参考服务。64 MiB 导入或分配不足是具体假设，原 stderr 不留存意味着精确失败原因未证明。

[RESOURCE_DIAGNOSTIC_PROTOCOL.md](RESOURCE_DIAGNOSTIC_PROTOCOL.md) 在新 context 前单独冻结，仅将内存提高到 profile 已允许的 256 MiB。候选、工作量、期望、compiler/target profile、objective、cost policy、120 秒 native cap、600 秒 context lifetime 和一个候选预算保持一致。未重跑未知操作，未把新结果归入旧 context。

完整新 measurements 为 424,435 字节，SHA-256 `4baf71f8a87adeabd5d971216ee323268c5f59f0f68a88aec4b9e56f64a3a31e`。分析器用 Python 整数读取原始 JSON，避免 u64 经浮点 JSON 数字舍入；逐条核对输入身份、冻结期望、独立任意精度公式、四条输出轨、子报告和聚合记录、二进制和工作量身份，以及全部计数。它还固定两份执行回执 SHA，检查 proof claim、Core/native subject 和 context。结果在 [results/resource_diagnostic_analysis.json](results/resource_diagnostic_analysis.json)。

| 实际执行 | baseline | candidate |
| --- | ---: | ---: |
| 不同工作量输入 | 128 | 同一 128 |
| 实际 native 调用 | 128 | 128 |
| ctypes 调用合计 ns | 728,589 | 752,954 |
| native 子进程 wall ns | 144,075,727 | 134,086,321 |
| reference 子进程 wall ns | 1,054,231,586 | 1,110,328,401 |
| 与冻结期望不一致 | 0 | 0 |

两次 native 使用同一 13,720 字节产物，SHA-256 `fecc31261fd320a33467ffbd5a094f30649efb389e3418fbcd183c6a0886cfdf`。调用计时包含 ctypes FFI，子进程和 reference wall 另存。没有以调用时间替代总成本，也没有据此声称吞吐、训练时间或优化获益。完整成本账本的服务器原始引用保存在分析和执行回执中；未知外部时间、token 成本不按零处理。

256 MiB 成功表明该资源配置能执行这个固定工作量，不证明原 64 MiB 故障的具体分配位置，也不证明所有宿主、程序或资源配置均可用。

## 字节身份、原始回执和复现

- 原冻结源为 `gate.py`、`test_gate.py`、`build_core.py`，由 `FROZEN_IMPLEMENTATION.json` 绑定。
- 源 Core 文件 SHA-256 为 `97421f1c5fd906977f0452ea1dafd80c2c90d67d144ce7446e2654208cd135cf`；服务器 canonical Core 删除唯一末尾 LF 后为 `ed82ef58cbcfbdb6871fc1c6001bdf1629e521efac22ebf9f4c43faca0e3490b`。已验证解析内容一致，见 `results/admitted_identity.json`。两个字节身份明确区分。
- 实际 interface 来源为 hepta-runtime commit `8da8ca25a59c186c155d9456ae17bd3836e53dd5` 的 `src/mcp/hia_tool_catalog.json`，Git blob `3a3d4f3100a3a4d1091f7af806da1049e5ccb18a`。Git Blob base64 原字节已独立验证 Git SHA-1；提取契约和来源身份在 `verify_contract.json`。
- Catalog SHA-256 为 `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`；实际后端、worker、profile 哈希和 artifact 引用均在回执内。
- 旧 bootstrap 缺少解释器、两次 malformed verification、首次 context calendar 到期、原 64 MiB VM fault 都保留在 discovery/operation/execution receipts。它们不被推广为语言不存在，也不被当作数学反例；calendar 澄清见 `LIFETIME_CLARIFICATION.md`。
- 原 64 MiB measurements 的早期文本镜像多一个末尾 LF。分析器只在去掉恰好一个 LF 后与服务器 artifact SHA 完全匹配时接受，保留镜像不改写。256 MiB 文件直接与服务器原 SHA 相同。

从 qualification 的 R17 根目录，仅复核已有材料，不启动新的 HIA 或云任务：

```bash
python hia_gate/analyze_native_results.py --output /tmp/r17-hia-native-analysis.json
python hia_gate/test_gate.py --output /tmp/r17-hia-oracle-recheck --norm-results norm_bridge/results/results.json --handoff fast/native_handoff.json
```

保守比较核是另一份独立协议，不能替换本候选的 unsupported 结果。其数学与历史开发覆盖已完成，原 context job `1a273831972-10ced-173fa` 仍返回 `HIA_OPERATION_UNKNOWN`。只观察原 request key，没有新建替代 key；其证明和执行必须按自己的回执报告，不能从本目录的成功推定。

## 对系统目标的实际作用

本工作提供了一条明确的 HIA 用途：把有数学整数边界的 cell 证书门接入真实的类型检查、原生编码和有限执行。检查器接受、编码身份、独立语义证明和测试被分开记录，调用端无需把经验 epsilon 当成真值。

仍开放的部分包括原核的独立机器模型降级证明、参数与真实 G/T/Q 的绑定、调用端 tie/zero-RHS 政策组合、跨不可信 cell 的认证、完整网络成本与新的任务效能。这项资格验证没有证明网络会自发形成有益 Neural Circuit，也没有证明 foundation model 能力或免 BP 的整体训练优势。
