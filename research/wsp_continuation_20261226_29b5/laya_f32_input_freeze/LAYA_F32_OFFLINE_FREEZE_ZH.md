# 真实 Laya 六张量 F32 离线事务输入冻结

## 冻结对象与任务范围

原生事务的真实前像是当前 Laya 候选的原始 `adapter.safetensors`：**9,988 字节、六个 F32 张量、2,379 个词**，SHA-256 为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。

历史父 adapter 为 **9,572 字节、四个 scorer 张量、2,313 个 F32 词**，SHA-256 为 `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`。这个文件没有 ACT 的 A、B 张量。父策略没有 ACT adapter，意味着其相对于冻结 base 的 ACT 有效增量为零；这不意味着我们观察到了一份全零或某个种子的历史 ACT A 文件。

冻结的诊断目标采用已明确的混合构造：**将四个 scorer 因子替换为真实历史父文件的对应字节，当前候选的两个 ACT 因子逐字保留**。目标 SHA-256 为 `9df4e4f18d21c76fc0c661e20e7970733a41e1ee86be34ef83ec48882fbdb3e2`，仍为 9,988 字节。

它仅用于验证隔离的原生参数写入、拒绝和逆写。它没有配套生成 production candidate manifest，没有通过完整 Actor，没有质量改善主张，**不能称为完整历史父模型，也不能把从该目标逆写当前候选称为恢复历史父策略**。逆写恢复的对象是事务开始时真实当前候选的全部 9,988 字节。

## 完整文件、张量与词映射

当前文件前 **472 字节**是 safetensors 长度字段和 JSON header，剩余 **9,516 字节**为连续 F32 payload。原始 dtype、shape、data offsets、完整无重叠覆盖和所有浮点词有限性均已验证。映射来自文件 header 的实际 offsets，不依赖 Python 字典顺序。

下表中所有区间采用左闭右开格式。

| 张量 | shape | payload 字节区间 | 完整文件字节区间 | 词数 | 诊断目标实际改变词数 |
|---|---|---:|---:|---:|---:|
| `model.act_head.2.A` | 1×64 | [0, 256) | [472, 728) | 64 | 0 |
| `model.act_head.2.B` | 2×1 | [256, 264) | [728, 736) | 2 | 0 |
| `model.scorer.1.A` | 2×768 | [264, 6408) | [736, 6880) | 1536 | 1536 |
| `model.scorer.1.B` | 4×2 | [6408, 6440) | [6880, 6912) | 8 | 8 |
| `model.scorer.3.A` | 1×768 | [6440, 9512) | [6912, 9984) | 768 | 669 |
| `model.scorer.3.B` | 1×1 | [9512, 9516) | [9984, 9988) | 1 | 1 |

四个 scorer 的替换支持为 2,313 个词，其中实际改变 **2,214 个词、7,882 个文件字节**。header 472 字节和 ACT 264 字节全部保持。这里的 2,214 是“当前候选到本诊断目标”的实际共同张量差异，不能与原训练记录中相对于当时初始化的全任务 changed-parameter 数混为一谈。

私有 `F32_WORDS.private.json` 保留全部 2,379 项的完整文件 offset、tensor 名称、tensor 内 flat index、二维坐标、当前与目标 little-endian F32 原词、changed 标记及目标来源。`CHANGED_MASK.private.json` 保留完整 eligible 集合与真正变化集合。原生组件应将字节精确编辑与数值转换明确区分；本冻结没有把 F32 值扩成 F64 再作为新的前像。

## 可交给原生核的准确合同

原生核接收 9,988 字节前像，以及各 9,516 字节的 expected/replacement payload。调用者必须绑定当前文件、诊断目标、header 及上述布局。原生核的固定布局写入并不等于一个通用 safetensors parser。

输入冻结要求完整 expected-old 比对、有限 F32 检查、固定写入范围以及逆写时交换 expected/replacement。二进制 F32 的非有限判定是 8 个 exponent bits 全为一；符号位和 mantissa 不应造成误判。ACT 不应成为可变输出：原生组件的进一步保护可以在第一遍要求 replacement 的前 264 字节等于 expected，并在第二遍只写 scorer 区间 [264, 9516)。这条实现保护由原生组件自己的冻结与实际资格记录负责，本报告没有冒称已执行该 HIA 核。

完整文件 header 和 ACT 的保持、每个可拒绝坐标、浮点边界、可变区间 alias、canary、成功写入与 inverse 完整 hash，均属于后续 native qualification；它们不需要 643 MB base checkpoint 或 GPU 前向，也不产生能力提升证据。

## 从真实权重获得的秩约束结果

同时对原文件的 F32 因子做了精确有理消元。每个 F32 值先解释为其精确二进制有理数，再计算理想实数矩阵乘积 (BA)，没有数值秩阈值，也没有梯度优化。

| 模块 | 父累计有效 adapter 的理想 (BA) 秩 | 候选累计理想 (BA) 秩 | 此次训练理想 (B_cA_c-B_pA_p) 的秩 |
|---|---:|---:|---:|
| `scorer.1`（4×768） | 2 | 2 | **4** |
| `scorer.3`（1×768） | 1 | 1 | 1 |
| `act_head.2` 可编辑块（2×64） | 0，无父 adapter | 1 | 1 |

第一层差值的前四列已给出四个 pivot；矩阵只有四行，因此秩精确为 4。父、子各自为 rank-2 LoRA，与差值为 rank 4 并不矛盾。后续 weight-space editor 应对修改后的累计 adapter 施加

\[
\operatorname{rank}(L_{parent}+\Delta)\le 2,
\]

而不是把 \(\operatorname{rank}(\Delta)\le 2\) 当作同一个约束；后者甚至会排除当前实际训练得到的这个终点。另一方面，允许任意 rank-4 增量也不够，因为其与父累计 adapter 的和可能不再是 rank 2。

该结果描述的是已观察因子的理想实数代数。原模型执行两次 F32 `linear` 并叠加 base，舍入顺序不同于先把理想 (BA) 合并到权重再执行一次 `linear`。本报告没有声称两种 GPU 前向逐字等价，也不能从这些秩证书推断哪条隐藏表示或哪个交易决策有缺陷。

## 实际执行与证据

冻结脚本在 ROG `/usr/bin/python3` 实际执行，源 SHA-256 为 `fa560064438579aec2260437a6122d1fa7ea06c2e3ded23bb6367bf2c2ec6e4f`。内部 CPU **0.058837366 秒**、wall **0.100896368 秒**。这个范围包括小文件读取、解析、目标构造、词清单、精确秩计算和输出写入，不含解释器启动。

实际新 Torch 导入、模型前向、GPU 初始化、base payload 读取、native 调用和 production 文件写入均为 **0**。冻结结果 SHA 为 `10f17aeb01a18b431e849632462bbd9b461ae1a4f06858581ee655b1948371b2`；私有八文件包 SHA 为 `7e085a19d875437d750080f2f166559ab227fbdade2c456c1c826187ad58d0d0`。所有原权重词与诊断目标保留在私有包，公共包只含布局、聚合结果、脚本及范围说明。
