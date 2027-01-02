# Gaussian 固定相邻树：新闭合 profile 的 ABI 与原所有者边界

状态：author/source-only。正式 HIA parser、compiler、Core VM、native、adopt、业务所有者操作均为 0。来源是 Hepta 固定 `4959d90065628ef211531e7272e74d4f980d11b3` 的 Core v9、借用字节 ABI、原 R50 add64/mul64 参考及 SSE2 叶；不是把旧 integer-count 或有限观察 R1 成绩转给本候选。

新显式 selection 为 `gaussian33-pairwise-rne-r1`，两个入口 `gp_seed` 与 `gp_step`。图完整匹配后才可选择专用 emitter；只有原 add64/mul64 的两个内部叶替换为已有 RNE SSE2 模板。正正规数除法、全部循环、相邻树、地址、拒绝、内存和提交都仍由原整数 Core 降低。没有新增通用浮点类型或 opcode，没有 DIVSD、FMA 或重结合。

## 帧格式

所有字均是未经宿主数值转换的 8 字节 little-endian u64；浮点字段承载 binary64 位模式。word load/store 使用原 Core v9 的合法未对齐操作。所有外部 buffer 必须是真实、完整、活着且互不重叠的借用根；这由原 native ABI/原 OwnedSlotLeases 一类机制和调用责任人共同约束，不由整数地址或 marker 自证。

### Model：1712 字节

| 字节偏移 | 内容 |
|---|---|
| 0 | `GPMODR00` 8 个 ASCII 字节 |
| 8 / 16 / 24 | ABI=1 / 节点数=33 / horizon=64 |
| 32..63 | 完整 model identity 的 32 个原始字节 |
| 64..95 / 96..127 | 原 p-rule / h-rule 身份的 32 字节 |
| 128 / 392 / 656 / 920 | 各 33 项的 p、RN(1−p)、h、RN(1−h) |
| 1184 / 1448 | 各 33 项未经重归一化的原 p/h 权重 |

Core 检查 p 在 (1/2,1−2^-11]、h 在 [2^-11,1/2)，权重在 [2^-20,1]，并逐项重新用原 add64 验证两个 complement 的精确位模式。h 的 complement 允许恰好 1/2，以包含靠近 1/2 时的 ties-to-even 情形。它不自行证明这些数组来自六个原 Gaussian rule，也不自行计算/验证这些 32 字节身份。原宿主必须以原完整 rule 文件、固定 packing schema 和完整 Model 字节绑定它们，不能接受 caller 随写的身份作为认证。

### State / Output：17584 字节

| 偏移 | 内容 |
|---|---|
| 0 / 8 | `GPSTATR0` / ABI=1 |
| 16 / 24 | 已消费观察数 t / horizon=64 |
| 32..63 | 与完整 Model 相同的 identity 字节 |
| 64 | 观察历史：第 i 位为第 i+1 个观察，0=负、1=正 |
| 72 / 80 | 原所有者 generation / 原版本 sequence |
| 88..119 | 本次输入 State 的完整身份字节；genesis 为零 |
| 120 | 完整帧提交 marker |
| 128 / 136 | 本步 evidence / 观察前 forecast-plus 的 binary64 位模式 |
| 144 | genesis 的固定树原联合权重总和 S0 |
| 152 | 必须为零的保留字 |
| 160..17583 | 2178 个质量，顺序 negative/positive × p-index × h-index |

State identity 不由上述 metadata 本身给出：原宿主还须保存并绑定整个 17584 字节的输入/输出摘要。generation 与 sequence 的数值相等不授予所有者权限。

### Control / Observation：128 字节

| 偏移 | 内容 |
|---|---|
| 0 / 8 | `GPOBSR00` / ABI=1 |
| 16 / 24 | expected t / 观察 0 或 1；seed 用 sentinel 2 |
| 32 / 40 | expected generation / expected sequence |
| 48..79 | expected Model identity |
| 80..111 | 宿主独立核验的完整当前输入 State 身份；seed 全零 |
| 112 / 120 | 两个零保留字 |

`gp_seed(model, control, output)` 要求 t=0、sequence=0、sentinel=2 和零输入 State 身份；不消耗观察、不做 hazard。它从原字面权重乘积构造 1089 项，固定树求 S0，一次逐项除法，再乘 1/2，复制成两个符号平面。evidence=1、forecast=1/2、历史=0。

`gp_step(model, state, observation, output)` 要求当前 State marker=1、0≤t<64、版本未溢出、全部显式绑定相符、历史高位为零。t=0 的两个预测分支原样返回质量；此后才做 h 转移。输出 t+1、sequence+1、同 generation，并把观察放入原历史第 t 位。t=63 的 shift=63 合法；t=64 在移位和写入前拒绝。改变 model、重置 t 或合成任意边缘合格质量不构成合法历史。

## 数值与提交

质量必须在 [2^(-64−14t),1]，且固定树质量和在 [1−2^-40,1+2^-40]。前步 metadata 的 evidence/forecast 和 S0 也有明确正正规有限范围。原宿主仍须证明它是本 owner 的真实 genesis/前次完整输出，结构检查不证明可达性。

每次调用只有一个新的局部 scratch allocation，43560 字节：原/新质量 17424、树工作区 17424、forecast 8712。归约前把完整输入复制到独立树区；每层相邻两项调用一次 add64，奇数尾项逐字提升。1089 项树 11 层、1088 次加法；2178 项树 12 层、2177 次加法。source、Model、Control 均只读。

所有域检查与数值检查先在局部 scratch 完成。普通拒绝 10 表示结构或输入域拒绝，11 表示工作区中数值拒绝；两者完整 Output 逐字不变，包括初始 marker 已为 1 的情形。分配失败是原 allocation trap，不伪装普通数值结果。最后写出时先将 marker 置零，写完整 header 与 2178 个真实计算质量，再置 1 并释放局部所有者。中断/VM 预算超限可能留下局部工作区或部分 Output；即使碰巧已见 marker=1，也必须拒绝缺少原普通 return=0、完整 buffer 回读、原调用终态和原 owner/current 检查的接受。

候选仅返回真实质量全帧、单步 evidence 与 forecast。后验参数均值/协方差、累计 evidence、业务使用和真实观察接线须沿各自明确的算子/原所有者接口另核；不借本 profile 的存在宣布它们已经原生化。

## 接入范围

此次最小 patch 仅给原闭合 binary64 dispatcher 增加一个显式 owner，并用原 compiler library 的 `binary64_sse2` 参数选中。原 AgentService 在固定 4959 仍不转发该选择；本候选没有修改它或伪造一个可用的 service flag。下一步若要在原服务执行，需要独立冻结正式 contract/installation 接线与资格协议。现有 integer-count/full-frame/旧 scalar 和 GEMM profile 的 source、context、安装及资格不变。
