# HIA-01：TemporalTrace V2 的完整域 lowering 接口

日期：2026-12-29。状态：接口与算术设计完成；没有创建 HIA context/candidate，没有运行 admission、编译、native evaluation、Rust 测试或采用。唯一写入是本文件。结论依据本轮实际读取的 live manifest、v9 opcode catalog、backend、lowering、validation profiles 与接口指南，不以分支研究中曾运行的内核代替当前安装资格。

## 1. 可执行结论

1. **当前不能直接写 i128/u128 HIA Core。** v9 的 `types` 和 `type_groups.integer` 最高为 i64/u64/isize/usize，`word_bits=64`；没有 i128/u128，也没有已登记的宽乘法或带进位 opcode。把 `int.mul.checked` 的结果声明成 i128 不符合当前语言契约。[L]
2. **完整原数值域可以用现有 u64 运算和定宽 limb 表达。** 下文给出 base-2^32、3-limb 状态幅值／分母、4-limb 乘积、固定 102 轮除法的构造。它保留 dt=u64::MAX、state=±2^64 和 drive=±2^27，不通过截短时钟或裁剪状态适配 backend。这是可供实现的域内算术推导，不是已取得的 HIA 验证结果。
3. **当前完整 lowering 尚不能称为 qualified。** live Agent backend 宣告支持所需 opcode、CFG 和 borrowed-byte 执行接口；但发布的独立 native refinement profiles 不覆盖本方案的循环、借用缓冲区入口及完整展开规模。单核实现即使之后获得有限执行证据，也不关闭完整学习图、采用与恢复的 HIA-01。[B][V][C]

建议下一步先形成一个独立的全域 limb Core 候选和冻结字节 ABI，取得其真实 admission／emit 或精确 refusal；将完整 native refinement 的 unsupported 结果单列。不要修改 compiler、安装选择、权限或 profile 上限，也不要删除原目标要求的 claim 来换取通过。

## 2. 已核验的 live 身份与真实指令

### 2.1 三种 digest 不可混用

默认 `hia_describe(section="manifest")` 的短摘要列出 v8；显式请求 `language_schema="hepta.hia.program.v9"` 成功，返回与用户指定完全相同的资源。默认摘要并不表示该安装不支持 v9。

| 身份 | 实际值 | 用途 |
|---|---|---|
| 服务工具目录 `catalog_sha256` | `e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9` | hia_read、context、candidate、verify、emit 等请求的目录绑定 |
| v9 language artifact SHA-256 | `695cf9e33444915c8e83d2d5f8af4c7da367c1c1c6d82a0d9be379a0748407d1` | 已保留语言对象的字节身份；不是上面的工具目录摘要 |
| v9 artifact 内容中的 opcode catalog digest | `de65169bc3c88a69dddd4049ea40a7109fd1a450f5bff1fc557bb93a929e9577` | 语言对象内部登记的 opcode catalog 身份 |

该语言对象的实际读取契约为：

```json
{
  "artifact": {
    "id": "a-21479ebd0a0245e8bf395eb68f0e2dd2",
    "sha256": "695cf9e33444915c8e83d2d5f8af4c7da367c1c1c6d82a0d9be379a0748407d1",
    "uri": "hia://artifacts/c20c9b6ca7044aa285be65f61dac1005"
  },
  "catalog_sha256": "e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9",
  "max_bytes": 65536
}
```

本轮返回 `status=completed`、`next_cursor=null`。字段来源为 live `hia_read`，不是自造资源地址。

### 2.2 与本方案相关的实际 opcode

| 用途 | v9 已登记且当前 direct backend 列出的指令 | 约束 |
|---|---|---|
| 常量 | `const` | `attrs` 必含 `value`；结果显式标量类型 |
| 整数算术 | `int.add.checked/wrap`、`int.sub.checked/wrap`、`int.mul.checked/wrap` | 同类型操作数与结果；checked 需要 `trap` effect |
| 标量除法／余数 | `int.div.checked`、`int.rem.checked` | 操作数仍至多 64 位，不能直接接受 102-bit n 或 65-bit s |
| 移位 | `int.shl.checked`、`int.shr.checked` | 两个操作数同整数类型；使用前固定合法移位范围及数值界限 |
| limb 提取 | `bit.and`、`bit.or`、`bit.xor`、`bit.not` | 没有另设 adc/sbb/mul-wide；进位借位由普通运算表达 |
| 判定 | `compare.eq/ne/lt/le/gt/ge`、`bool.and/or/not`、`select` | `select` 的两个候选同标量类型；不能依赖它跳过先前会 trap 的计算 |
| 转换 | `int.cast`，属性 `mode` | checked 模式增加 trap；本设计主要以 u64 保存规范化 limb，避免窄化隐患 |
| 字节接口 | `buffer.len`、`buffer.load.u64.be`、`buffer.store.u64.be` | v9 的 8 字节访问先检查完整范围；允许非对齐偏移；借用与读写 effect 仍必须正确 |
| 控制／调用 | terminator `ret/jump/branch/trap`；opcode `call` | 显式 SSA block 参数、callee interface、effect 和资源流检查 |

v9 profile 名为 `closed-ssa-fixed-width-byte-memory-64-v9`。Core admission 的 owner 为 `hepta.hia_program.verify_program`。当前 Agent backend 是 `hepta.hia.program.direct-linux-x86_64.v1`、目标 `x86_64-unknown-linux-gnu`，输出 `object/shared`；canonical lowering 使用固定 stack slots、scratch registers、source block order 和显式控制转移。服务 emit 不允许把缺失能力静默交给 LLVM 或外部 assembler。[L][B][A]

## 3. 必须保留的 V2 数值语义

本轮接口审查读取的是格式化前 `temporal_trace_v2.rs::integrate_q61`，源码 SHA-256 为 `1f9e5cd1652931b31c62fbfaa0e5df46916ae00880ce8270b44874ef12a21d42`。随后必需 fmt 只对该生产文件的初始化表达式换行，最终源码 SHA-256 为 `e1a1f48364d34bff7d273d05292ec8b96446bf51eeaa35510ab0a80d33c84c61`；以下数值契约保持一致：

- Q24 输入 `drive` 满足 `|drive| <= 2^27`，`F=2^37`，缩放目标 `D=drive*F`。
- Q61 权威状态 `X` 满足 `|X| <= 2^64`；首次状态是 D。
- `1 <= tau <= 86400000000`，数值入口保留 `1 <= dt <= 2^64-1`。
- `s=tau+dt`，`n=tau*(X-D)`；`q=trunc0(n/s)`，`r=n-q*s`，`b=D+q`。
- 若 `b>0 && r<0` 则返回 `b-1`；若 `b<0 && r>0` 则返回 `b+1`；否则返回 b。

这等于对完整 `(tau*X + dt*D)/(tau+dt)` 向零舍入。**仅计算 `D+trunc0(n/s)` 是错误 lowering。** 例如 `X=1, drive=1, tau=dt=1` 时，D=137438953472，q=-68719476735，r=-1，b=68719476737；正确结果是 68719476736。符号反转的对称输入必须得到 -68719476736。

不允许计算 `dt*D` 后再假定 i128 足够：有效端点 `dt=2^64-1, D=2^64` 的乘积已经超过有符号 i128。分解式满足 `|n|<2^102`、`0<s<2^65`，才是本方案的内部界限。

输出 Q24 投影为 `trunc0(X_next/F)`；投影不是下一步权威状态。HIA 输出仍须保留完整 16-byte signed big-endian 状态，供现有 V2 checkpoint 编码使用，不改变 hash domain 或 CJ03 身份。

## 4. 建议的具体 ABI：完整状态一次交付

以下是**待实现的新候选接口**，不是服务已经发布的函数：

```text
fn temporal_v2_step_be(input:readbuf, output:mutbuf) -> (u32)
  effects(read,write,trap)
```

单坐标输入固定 40 字节，输出固定 24 字节：

| 区域 | 偏移 | 编码 |
|---|---:|---|
| input | 0 | X：16-byte signed big-endian，两补码 |
| input | 16 | drive：8-byte signed big-endian，Q24 |
| input | 24 | tau：u64 big-endian |
| input | 32 | dt：u64 big-endian |
| output | 0 | X_next：16-byte signed big-endian |
| output | 16 | projected_q24：8-byte signed big-endian |

建议 Core u32 返回码：0 成功；1 长度不符；2 状态越界；3 drive 越界；4 tau 越界；5 dt=0。先完成全部输入域／输出长度检查，再计算，最后才写输出；拒绝路径保持输出原字节。输入和输出为稳定、互不重叠的同步借用区，不接受调用者提供的任意地址。

当前 Agent borrowed-byte ABI 明确允许一至八个 borrowed buffers 与标量参数、恰好一个 u32 返回。每个 buffer 最多 1 MiB，整个 workload snapshots 最多 32 MiB；每次重复使用新初始字节，并观察所有外部字节，包括确认 abort 前的写入。这个 Core u32 状态不可混同于 native wrapper 的 ABI 状态。[B][F]

下面是符合已读 workload.v2 字段形状的**单个有效零状态样例**，不代表覆盖或通过：

```json
{
  "schema": "hepta.hia.agent.workload.v2",
  "foreign_buffer_exports": [
    {"function": "temporal_v2_step_be", "max_buffer_bytes": 40}
  ],
  "cases": [
    {
      "function": "temporal_v2_step_be",
      "arguments": [
        {"bytes_hex": "00000000000000000000000000000000000000000000000000000000000000010000000000000001"},
        {"byte_length": 24, "fill_byte": 165}
      ]
    }
  ],
  "warmup_iterations": 0,
  "repetitions": 1
}
```

该输入是 X=0、drive=0、tau=1、dt=1；预期 Core 返回 0，全部 24 个输出字节为零。完整候选仍需明确导出该函数，并通过现有 Core／foreign-buffer ABI 检查。

若后续需要批量宽度 1..256，可另立 batch ABI：32-byte u64-be header `[version=1,width,tau,dt]`，随后每坐标 24-byte `[X_i,drive_i]`，输出每坐标 24 字节。最大输入 6176 字节、输出 6144 字节；先校验整个批次再写出，避免半批拒绝。它是新的被测接口，不可把单坐标结果自动当作 batch 资格。

### 标量备选 ABI

也可用六个 unsigned scalar words：`old_hi, old_lo, drive_bits, tau, dt, word_index`，单个 u64 结果；word_index 选择下一状态的高／低 64 位或投影。前五项完全保留原输入，至少两次调用取得完整状态，并对非法输入 trap。两次调用必须绑定同一不可变程序／lease、同一输入和版本，完整配对后才交给状态 owner。它避开 borrowed entry，却增加重算与交付一致性成本；102 轮 CFG 仍不进入现有 native proof profile。

## 5. 定宽 limb 算法及不溢出界限

约定 `B=2^32`、`M=B-1`。每个 limb 使用 u64 承载，但规范化后始终在 `[0,M]`；数组下标按 little-limb 顺序。符号是独立 bool，零统一为非负。以下为算术伪代码，具体 Core 须使用第 2 节真实 opcode 与显式 SSA CFG，不能把伪代码操作名当作新 opcode。

### 5.1 无 i128 地解析原始输入

读取 X 的两个 u64-be words `(hi,lo)`。恰好以下三类覆盖完整合法状态：

- `hi==0`：非负，幅值为 lo。
- `hi==1 && lo==0`：正端点 2^64。
- `hi==u64::MAX`：负值，包含负端点 -2^64；其他 hi 均拒绝。

负值幅值的低 word 可由 `int.sub.wrap(0,lo)` 得到，高幅值 limb 在 lo=0 时为 1，否则为 0。这样从未对有符号最小值做 abs，也没有将高字截掉。

drive 原始 word `w` 仅接受 `w<=H` 或 `w>=2^64-H`，其中 `H=2^27`；后一类幅值为 `0-w mod 2^64`。令幅值为 d，缩放后的 D 不做 u64 的 `d<<37`，而是直接构造：

```text
Dmag[0] = 0
Dmag[1] = (d << 5) & M
Dmag[2] = d >> 27
```

`d<<5 <= 2^32`，完全可由 u64 表达；d=H 时精确保留高 limb=1。按符号与幅值加减求 `Delta=X-D`，得到幅值 A 和符号 neg；`A<=2^65`，3 个 limb 足够。异号做幅值相加，同号比较后做较大减较小，不能先在 i64 中求差。

### 5.2 65-bit 分母与 102-bit 乘积

将 tau 和 dt 各分成两个 32-bit limbs。逐 limb 加法 `z=d_i+t_i+carry` 的上界为 `2B-1 <2^33`；低 32 位留下，高位进位。最后保留第三 limb，得到 `S=tau+dt`。不能先做可能溢出的 u64 总加法。

计算 `N=A*tau`，使用 3×2 个 limb 的学校式乘法和 5 个临时输出 limb：

```text
N[0..4] = 0
for i = 0..2:
    carry = 0
    for j = 0..1:
        z = A[i]*tau_limb[j] + N[i+j] + carry
        N[i+j] = z & M
        carry = z >> 32
    N[i+2] = carry
```

每步所有被加 limb 和 carry 均不超过 M，故
`z <= (B-1)^2 + (B-1) + (B-1) = B^2-1 = u64::MAX`。
乘积及两次逐项累加都不溢出 u64。由于 A<=2^65、tau<2^37，完整 N<2^102；第五个临时 limb 必为 0，第四个 limb 小于 64。保留／核对该事实后才使用前四个 limb，不能以截断掩盖实现错误。

### 5.3 固定 102 轮的完整除法

求非负 `Q=floor(N/S)`、`R=N-Q*S`。初始化 Q=0、R=0；按 k=101 至 0 消费 N 的全部可能有效位：

```text
bit = (N[k//32] >> (k%32)) & 1
C = 2*R + bit
ge = (C >= S)
R = C-S if ge else C
Q = 2*Q + (1 if ge else 0)
```

N 用 4 limbs，Q、R、S 用 3 limbs。bit 的 limb 选择可用 compare/select，移位量始终 0..31。实现循环计数使用 `left=102`，仅在 left>0 的分支计算 k=left-1，避免 unsigned 计数器在末轮下溢。

循环不变式是“已读 N 前缀 = Q*S+R 且 0<=R<S”。因此 C<2S<2^66，3 limbs 远足够；只需至多减一次 S。每个移位加位临时值 `<2^33`。Q 的任一前缀商不超过最终商；由于 dt>0，有 `tau/S<1`，最终 Q<2^65。

无符号比较先比较高 limb，再比较次高、低 limb；或显式组装合法的低 64 位后作同类比较。减法可统一使用 `z=a_i+B-b_i-borrow`，z 在 `[0,2B-1]`，下一 borrow 是 `z<B`，结果 limb 是 `z&M`。即使预先计算未被 select 选中的 trial subtraction，每一步仍非负且不超过 u64；不可依赖 select 的惰性求值避免 checked trap。

102 轮是此算法固定的迭代上界，不是 102 次外部 HIA 调用；除法在一个函数 CFG 内完成。

### 5.4 恢复符号、完整舍入与输出

n 的符号就是 Delta 的符号。用该符号与 Q 的幅值恢复带符号商，再以 3-limb signed-magnitude 加减求 `b=D+q`。若 R 非零、b 非零且 b 的符号与 n 的符号相反，则将 **b 的幅值减一**；其他情况保持。这正好实现 Rust 的两条 ±1 修正，不使用任何浮点数。

域内 b 位于 X、D 之间；修正对应完整平均向零舍入，因此最终仍满足 `|X_next|<=2^64`。输出前检查规范化幅值与端点条件，再编码成原来的 16-byte signed big-endian：正值直接高／低 words；负值使用两补码的 bit.not 与显式 carry，保留 -2^64 的高 word 全 1、低 word 0。

投影幅值可精确取 `mag >> 37`。对 3 limbs 具体为
`(mag[2] << 27) + (mag[1] >> 5)`，再恢复符号；mag[0] 及被丢的低位只影响不足一 LSB 的部分。结果范围为 `[-2^27,2^27]`，但完整 Q61 状态仍写出并进入后续状态链。

### 5.5 界限汇总

| 中间量 | 域内上界 | 表示／临时值 |
|---|---|---|
| 状态与 D 幅值 | <=2^64 | 3×32-bit limbs + sign |
| Delta 幅值 | <=2^65 | 3 limbs + sign |
| S | 0<S<2^65 | 3 limbs |
| N | 0<=N<2^102 | 4 limbs；乘法暂存第五 limb 并核对为零 |
| 乘加 z | <=2^64-1 | 一个 u64，包含 carry 的完整值 |
| 加法／移位／减法辅助 z | <2^33 | 一个 u64 |
| 除法 C | <2^66 | 3 limbs |
| 商幅值 | <2^65 | 3 limbs |
| 最终状态／投影 | <=2^64 / <=2^27 | 原 16-byte / 8-byte signed BE |

该构造对原域全称成立的依据是上述整数不变式；本次没有把这些推导包装为 SMT、Lean 或 HIA native refinement receipt。

## 6. 基于真实语法的最小源片段

下面只为乘法内层 `z=a*b+acc+carry` 提供一个小型 authoring 候选。语法与 opcode 来自已读 v9 catalog 的完整示例；**本次未提交 admission、未编译、未证明或执行**：

```text
hia-asm.v1 hepta.hia.program.v9 temporal_limb_probe
fn madd32(a:u64,b:u64,acc:u64,carry:u64) -> (u64) effects() entry(entry)
block entry(a:u64,b:u64,acc:u64,carry:u64)
  product:u64 = int.mul.wrap(a,b)
  partial:u64 = int.add.wrap(product,acc)
  answer:u64 = int.add.wrap(partial,carry)
  ret(answer)
end
```

其 Core 对任意 u64 输入有明确的模 2^64 语义；作为 limb 内层使用时，调用者先建立四个输入均<=M，上一节证明此时模运算结果等于完整整数结果。不能把这些调用者不变式省掉，也不能把 helper 的潜在资格自动传给整个除法和 Cell 图。

选用 wrap 乘加是为了匹配已发布的 unsigned 机器证明子集；不允许借此吞掉原 V2 输入越界。真实端到端候选必须先按第 4、5 节验证原输入，再保证所有 limb 的内部规范化。

## 7. Qualified profile 的具体缺口

| 层次 | 已发布范围 | 对本候选的影响 |
|---|---|---|
| Core admission | 完整 Core 类型、effect、CFG 参数和资源检查 | 能否接受实际候选需真正调用；discovery 不是通过 |
| 行为等价 | exact Core identity；至多 12 输入位的纯无环穷举；另有受限 pinned-Z3 结构 profile | 不覆盖完整 V2 域与此循环；同一 Core 自反等价不证明等于 Rust／独立数学 oracle |
| 默认 Agent native refinement | 一函数、unsigned scalar、无环、<=16 blocks / 64 ops；无 borrowed 或 foreign entry | 缓冲 ABI 与 102 轮 CFG 均越界 |
| 显式 scalar-call native refinement | primitive v8/v9；一个明确 export；2..4 个可达函数、每函数单块；unsigned、纯计算／trap；<=64 源 ops / 32 call sites / 256 展开 ops / 128 展开 calls | 不能用函数拆分隐藏循环或本算法的展开规模；仍不支持 buffers、分支、signed types 或多结果 |
| encoding_check | 从相同实现重新派生对象／最终映像并核对绑定 | 不是独立完整 lowering 证明 |
| borrowed-byte evaluation | VM 与 native 的完整 byte snapshots；独立 native refinement 标为 unsupported | 可以成为未来有限执行证据；若 frozen objective 要求 lowering_refinement，仍不能进入采用 |

默认 profile 的 artifact 名含 `single-borrow`，但当前 **Agent service 的 entry_abi 明文排除 borrowed/foreign entries**；不可拿 standalone guide 中的一借用能力覆盖服务实际限制。显式 scalar-call profile 已通过 live discovery 发布，确实可由 `hia_verify` 选择，但它不是循环或大整数 profile。[V][C][F]

把此具体除法展开成无环程序也不能直接过门：每轮有多次 limb 移位、比较、减法及选择，102 轮的实际展开规模超过当前 64／256 操作预算。这里判断的是本构造与已发 profile 的不匹配，不声称已经证明所有可能的其他 lowering 都不可能适配。

若要完整内核的独立 all-input native refinement，仍需要单独受审的有界循环／更大程序／相应 ABI 支持，或另一个真正落在既有 profile 内且保持完整域的实现。不能在本任务中调大上限、修改 compiler 或将 unsupported 改写为 passed。typed scalar module guide 所述独立 source-tree component 也不是一个可自行填入 Agent 的新 backend profile。

## 8. 下一步的具体调用与验收对象

本阶段只交付设计。后续执行者应沿现有接口取得真实返回值，再传给下一步；下文 ctx、candidate、source 等均指届时新签发对象，不是可直接提交的伪造引用。

1. **保留源与输入契约。** 使用 `hia_artifact` 的 `source={kind:"utf8",text:...}` 或已授权路径形式，绑定本轮服务 catalog 和 `hia-artifact-v1`。保留完整 limb 源、精确 V2 oracle 输入／输出、workload、objective、cost policy。保留输入域端点，不以 12-bit 小域替代。
2. **冻结 context。** `hia_context` 使用 issued compiler/target profile、objective/workload artifacts 和显式 budget；其中 `max_memory_bytes` 是 unsigned decimal string。baseline 必须明确对应 V2 精确语义；V1 数值规则不同，不能当作要求等价的基线。
3. **导入候选。** `hia_candidate` 的 change 为 `{kind:"import",format:"hia-asm.v1",source:<issued artifact>}`，或实际 Core JSON；context 传 `{id,sha256}`，catalog 使用服务目录 e2f7...。保留候选 Core 的原返回身份。
4. **分离 claims。** `hia_verify` 对 `subject={kind:"core"}` 请求 `core_admission`；`behavior_equivalence` 需要准确非空的 baseline Core。完整域的数学／Rust 对照仍须单独保留，不能用 reflexivity 或有限样例代替。
5. **需要时构建，保持未执行标识。** `hia_emit` 使用本轮 backend、`codegen={kind:"canonical",lowering_profile:<issued pair>}`、`output_kind:"shared"` 和该候选的 admission receipt。无 LLVM／外部 assembler fallback。构建成功仍不是运行成功。
6. **核对实际 bytes。** native `hia_verify` subject 必须是 `native_artifact`，并绑定同次 emit 的 `build_receipt`、`native_artifact` 和 backend。`encoding_check` 与 `lowering_refinement` 分列；完整候选的 profile 越界要保留 unsupported，不能换小 helper 充当完整候选的 proof。
7. **后续有限 qualification。** 在已冻结且获准的非生产预算内，对实际 emitted object／ELF、独立 arbitrary-precision oracle、完整外部输出 bytes 作比较；包括极值、符号、跨 64-bit 分母、两类余数修正、拒绝时输出未改与恢复。此次不执行这些调用，不采用到 slot。

对小型、真正符合 scalar-call profile 的单独程序，`hia_verify` 使用 issued `hia-validation_scalar_calls-v1`，`claims=["lowering_refinement"]`、`base_program=null` 和实际 native-artifact subject。该 profile 自行绑定 layout；**不要在 wire subject 中添加 `artifact_layout`**。它的结果不能移用于其他 source、plan、ELF 或完整 V2 程序。[C][Q]

### 必须保留的端点和交付检查

- X=±2^64、drive=±2^27，含相反符号的最大差值；tau=1 与 T；dt=1 与 u64::MAX。
- S 正好跨过 2^64 的邻近输入，以及 N 的最高有效位；确认进位不会被丢弃。
- 正 b／负余数、负 b／正余数、b=0、r=0 的四类路径；原权威低位不同但 Q24 投影相同的状态也须区分。
- `qualify_reference.py` 当前随机 dt 的上界为排他的 u64::MAX，列出的边界也最多到 u64::MAX-1；新的 lowering 数值契约应显式另加 dt=u64::MAX，不能据旧采样省略它。这里只陈述已读脚本范围，不推断其他未审查用例也缺少该端点。
- 完整 16-byte 状态的 big-endian 编码、负端点、投影、拒绝码和未写输出都需要真实字节观察；不能只比返回的低 word。

## 9. 与完整 HIA-01 的边界

上述 ABI 只计算下一 Q61 状态及 Q24 投影。现有 Rust `step()` 还校验 frontier、scope/objective/body、sequence/clock、输入身份和宽度；计算 checkpoint digest、prediction error 和 active fraction；持久 owner 又负责提交、见证、恢复与采用。这些职责没有因算术 lowering 方案存在而进入 HIA。

因此仍需同一候选下的完整输入／状态／损失／更新／采用路径同构比较、真实执行与恢复。native 发现中 `worker_owner=hosted-python`、`whole_native_delivery_qualified=false`、`universal_refinement_proved=false` 的限制继续成立。此文没有改写权限或给出生产部署资格。

## 10. 证据定位与冻结字段

以下 URI 均由本轮 live server 发出，可用第 2 节的服务 catalog 与完整 artifact 引用读取；不由 ID 拼装 URI。

| 标记 | 对象 / profile | SHA-256 | 已发 artifact URI |
|---|---|---|---|
| M | agent manifest | `e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53` | `hia://artifacts/193156da8c4046f38b30e2793ea213f2` |
| L | v9 opcode catalog | `695cf9e33444915c8e83d2d5f8af4c7da367c1c1c6d82a0d9be379a0748407d1` | `hia://artifacts/c20c9b6ca7044aa285be65f61dac1005` |
| B | `hia-backend-v1` | `18cdaa12f5fec3c6068fba5ee203b800fa9b6032a997038638e7c06d2b2f2b76` | `hia://artifacts/885d626a71454687b8dcf1dda6d93369` |
| A | `hia-lowering-v1` | `863aec21c079762f40f6d77bf4bda1b05a7e4b5c0a90893b82044f7cc5a8723a` | `hia://artifacts/aa5e3cbd123b4667af8dfcb542f4d6a8` |
| V | `hia-validation-v1` | `df7493b2abc2601a5dd591f975298b41dff80eb74a97b610109b5be30cd59a8b` | `hia://artifacts/ad3e4ee3367c4b3881b59ffe69357916` |
| C | `hia-validation_scalar_calls-v1` | `a5e07e3bd9813c1d3672268f82eee911c61f89ea5ddcf743fd909afd4b5c3426` | `hia://artifacts/800f9628c4b044f686ed806ee8016e57` |
| F | borrowed buffer lifecycle guide | `19da24a8bd3480cc169e9eceeb065b4ca7b94bb381708cb0c28795738e065aa2` | `hia://artifacts/3711408d81b34f93b692b03959bff702` |
| Q | verification request examples | `1b149a71b520f638bafc530ad4576828b0700487db25fec85e7c3194cd934dbb` | `hia://artifacts/c5df63be20234ad0ab082ab18cdc1083` |

主要 artifact ID：M=`a-6a52baa79b384478a0a4db9c9b1d823d`；L=`a-21479ebd0a0245e8bf395eb68f0e2dd2`；B=`a-dce0d685ade049dcbfb636a4308cc6a1`；V=`a-11732faa103b43a4abfb7b652691471c`；C=`a-49aada3054de4bf1bc6b8e1752fc35c4`。

其他实际 profile pairs：

| id | SHA-256 |
|---|---|
| `hia-artifact-v1` | `446331ac5e87a161a49a3df0330aabf3d38273b481c4637ebc15ff28635c1d1a` |
| `hia-compiler-v1` | `d182764194579f7a23cb78f88c245dfe15dd5f3fe993ff237dc5cc95b23ff31f` |
| `hia-target-v1` | `1b899b87637db6848c49d31e6df0b66cde994ee3d2a5a426141bc2468d080dd7` |

安装观察中的 worker SHA-256 为 `66cafa9be89f637b5cff3ac4d66430d2282c16830399542db4920a44426d7498`，backend implementation SHA-256 为 `b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98`。这些身份只绑定本次 discovery，不授予执行权。

本地依据为 [IMPLEMENTATION.md](IMPLEMENTATION.md)、[qualify_reference.py](qualify_reference.py) 和 [temporal_trace_v2.rs](../../../codex-rs/hepta-neuron/src/temporal_trace_v2.rs)。本轮读取根 HEAD 为 `caa241095262e045e09579f432bddcd15f311e22`；Rust 源码摘要见第 3 节；两个本地说明／参考文件摘要分别为 `b908a66b5f12e296dc1bfc8eb2f7ce9851a862d6bd96833d6e9ca34508dffbba`、`3c5301e4902b5d8418a4bdbcb1d309aec64d05e7a81e83f954d4475947696d94`。

工具目录的完整尾页未在本轮缓存重置后重新取得；本文的调用字段依据实际工具声明及已完整读取的 verification examples，不宣称独立校验了整份 inputSchema。已完整读取的语言／backend／validation 对象足以确定 i128 缺失与本候选的 profile 边界。未调用候选导入／验证／发射／执行工具，也没有新 qualification receipt。

