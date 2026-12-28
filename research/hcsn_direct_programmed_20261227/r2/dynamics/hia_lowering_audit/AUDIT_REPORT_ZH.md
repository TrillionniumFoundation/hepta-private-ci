# HIA Bayes 的 Safe Core lowering 支持审计

## 结论

当前已安装 HIA 可以直接生成并执行已经封存的 Q24 Bayes 程序，但其独立 Safe Core checker 不能为该程序建立 Core 到最终 ELF 的语义证明。实际缺口有两项：`int.mul.checked` 和 `int.div.checked`。前者在服务返回的第一个诊断中出现；后者被这个先行拒绝遮住了。两项同时缺少独立 Core 语义和对应的机器码语义。该结论来自版本绑定、真实最终 ELF 的字节核对，以及未修改 decoder 的实际调用，不是对工具名称的推测。[1–4]

本阶段只封存审计，没有改变 checker、安装服务、原 Bayes 程序、权重或已经完成的 projective 模型。`AUDIT.json` 中 `audit_reproduced=true` 只表示支持性审计成功复现；`all_input_native_refinement_proved=false` 保持明确。[1]

## 版本和产物身份

源码固定在 `TrillionniumFoundation/Hepta` 的 `e8e4620c38ddad64a57a8fc54aed027fb85b82b7`。完整源码字节已按 Git blob 身份和 SHA256 核对。最关键的两个文件还与原服务独立 refinement receipt 的 `source_identity` 精确一致：

| 文件 | SHA256 |
| --- | --- |
| `hia_safe_core.py` | `fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78` |
| `hia_safe_core_x64.py` | `dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9` |
| 原 canonical Core | `7f4cd2b9fb57529da00f201e8cd84fe67c121fefd4d28868f14f525c0efaeb5e` |
| 原 object | `49aa67c5cedad26a104f0930b88e86b57d0328333a6aebcc703f49d2c0e5510b` |
| 原最终 ELF | `a8a351deb6c9116848c781fc03bf3a92cde5bdb9eb624e9cfc91495450035d67` |

新读取的安装 manifest、原 build receipt 与 refinement receipt 的 backend、worker、catalog、native helpers 四组身份相同。审计读取的是当前安装声明与原精确产物，没有用新源码版本替换旧 receipt 的含义。生产 lowering 的附加源码用于解释观察到的指令模板；已安装独立 checker 的逐文件匹配结论只施加于明确出现在 receipt 中的文件。[1–3]

## 实际支持矩阵

| 操作 | 原生产后端 | 独立 Core 模型 | 原真实机器码 / decoder |
| --- | --- | --- | --- |
| unsigned checked add | 支持 | 支持；结果回绕时产生 abort 路径 | `ADD` + unsigned carry branch，已支持 |
| unsigned checked subtract | 支持 | 支持；左值小于右值时产生 abort 路径 | `SUB` + unsigned borrow branch，已支持 |
| wrapping multiply | 支持 | 支持低位乘积 | 64 位 register-register `IMUL` 已支持 |
| unsigned checked multiply | 支持 | **不支持** | 原 Bayes 使用 `48 f7 e1`，即 `MUL RCX`；decoder 拒绝 |
| unsigned checked divide | 支持 | **不支持** | 原 Bayes 使用 `48 f7 f1`，即 `DIV RCX`；decoder 拒绝 |

Safe Core 的 F7 指令组只接收 group 2 的寄存器 `NOT`，不接收 unsigned MUL 的 group 4 或 DIV 的 group 6。已有 `IMUL` 是双操作数指令，保存低 64 位，carry 来源于有符号截断；这不能代替 checked unsigned MUL 的完整 128 位 `RDX:RAX` 结果。其 undefined ZF 被建模成新的任意布尔变量，也不能在扩展中直接继承旧标志位。[4–6]

原生产 lowering 对 checked unsigned MUL 发射 `MUL RCX; TEST RDX,RDX; JNE abort`。对 unsigned DIV 先检查除数非零，再执行 `XOR RDX,RDX; DIV RCX`。这些模板与实际最终 ELF 中的字节一致，但“看起来正确”和编码重生成一致都不能替代独立模型证明。[2,4,7]

## 可复现检查

`audit.py` 执行了以下有边界的检查：

1. 固定源码、manifest、Core、object、ELF 的字节身份检查；安装身份交叉核对。
2. 从真实 canonical Core 清点 **58 个操作、3 个 block、1 个函数**。其中 **7 个 checked MUL、3 个 checked DIV** 超出独立操作集合；函数、block 和操作数量均处于原 profile 的 `1 / 16 / 64` 上限内。
3. 调用原始 decoder 的 **10 个独立指令探针**：ADD、SUB、双操作数 IMUL、NOT 被接收；unsigned MUL／DIV、signed full IMUL／IDIV、窄 DIV 和内存 DIV 被拒绝。
4. 从原 ELF 反汇编定位 **7 个 MUL、3 个 DIV**，将地址映射回原 PT_LOAD 的文件字节后逐个调用相同 decoder。十处均返回原始 `E_HIA_SAFE_CORE_MACHINE: unreviewed unary instruction`。

探针只验证 decoder 的接收/拒绝行为。它们不是对 ADD/SUB 或其他完整程序的新增正确性证明。原服务 receipt 仍为 `unsupported`，`queries=[]`、`solver=null`：拒绝发生在 `_profile` 的操作集合检查，早于 object/ELF 绑定、独立解释和 Z3 求解。因此加长求解 deadline 不会解决这个结果。[1,3,4]

复现命令（源码目录和研究证据目录可独立指定）：

```bash
python -B audit.py --source-root upstream_e8e4620 --evidence evidence --output rerun
```

依赖为 Python 标准库与 `objdump`。该审计不需要 GPU、不执行任意 ELF，也不安装或修改 HIA。[1]

## 最小候选扩展必须承担的义务

下一阶段可以在独立副本中实现以下四层，不改变已安装 profile 的现有解释：

1. **Core checked unsigned MUL**：以扩宽的非负乘积计算低位结果，并在超出声明 unsigned 宽度时产生 abort；不能仅添加 allowlist 条目。
2. **Core checked unsigned DIV**：除数为零时产生 abort；有效路径为无符号整数商。第一版可明确限制新增操作为 u64，避免未经验证地扩大窄位宽、signed 或 pointer 范围。
3. **x64 隐式寄存器语义**：MUL 必须先读取旧 RAX 和源寄存器，正确处理源与 RAX/RDX 别名，再写 RDX:RAX。DIV 必须读取完整旧 RDX:RAX 和旧除数，处理零除与商超出 64 位的故障，写出商与余数。undefined flags 必须保持保守。只接收审查过的 64 位寄存器形式；其他 F7 形式继续拒绝。
4. **完整产物义务**：沿用现有 caller nonvacuity、机器内存边界、SysV 栈/保存寄存器、全输入终止覆盖，以及返回/abort/调用方内存一致性五项义务。保留原 Core 中的输入 guards；范围推导只能证明算术路径安全，不能删除不合法输入的 abort 要求。

已封存源级范围给出了 `R≤2^24`、action/observation≤1 时所有算术中间值小于 `2^50` 且分母为正。这为首个固定 Bayes 候选提供了有限目标，但该源级定理本身不证明机器代码实现它。新增候选仍需真实产物绑定、错误分支、溢出、零除、隐式寄存器别名、flags、机器码 mutation 的证据；超时或未建模路径必须保留为未闭合。[3,8]

任何候选成功都必须发布新 checker 身份和独立结果，不能重用原已安装服务的支持性结论。安装更新、原生全输入证明、实际服务采用是三个不同阶段，本报告只完成第一步之前的缺口定位。[3,6]

## 证据索引

[1] `evidence/AUDIT.json`、`audit.py`、`evidence/bayes.objdump.txt`。

[2] `evidence/installed_manifest.json`、`evidence/bayes_build.json`、`receipts/manifest_*_worker.json`。

[3] `evidence/installed_refinement_evidence.json`；原服务精确 `unsupported` 结果与 source identity。

[4] `upstream_e8e4620/hepta/hia_safe_core_x64.py`：`decode`、`Executor.run`；完整文件 SHA 见上表。

[5] `upstream_e8e4620/hepta/hia_safe_core.py`：`OPERATIONS`、`_profile`、`_Theory.reference`、`validate_safe_core_artifact`。

[6] `upstream_e8e4620/docs/HIA_SAFE_CORE_MACHINE_VALIDATION.md`，SHA `a3907ed1290fdea13e9803514d74617a68d7732671406029c4a87b9e81236d7e`。

[7] `upstream_e8e4620/hepta/hia_program_native.py`、`hia_machine_x64.py`；原 Core/object/ELF 保存在 `evidence/`。

[8] `evidence/source_bounds.json`、`evidence/bayes.hiaasm`，均为先前封存阶段的原始字节副本。
