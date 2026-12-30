# 已使用 HIA direct profile 的浮点能力核对

**本轮真实编译/执行过的 `hepta.hia.program.direct-linux-x86_64.v1` 没有原生 f32/f64 类型，也没有浮点 add、mul、FMA 或整数/浮点数值转换 opcode。** 这不是说它“只支持 u64”：该 profile 支持多种有符号/无符号整数、bool/unit 以及受控内存资源。PRICE 组件选择 u64 ABI 来搬运 FP32 原始位并做数值次序比较，不代表后端已支持 FP32 算术。

本检查只读源代码、现有文档与原 build receipt。没有导入/调用编译器模块、执行 profile 函数、编译新的 HIA、加载 ELF、运行模型或修改 Runtime/CI。

## 来源绑定

- 实际 PRICE build receipt 的 profile：`hepta.hia.program.direct-linux-x86_64.v1`；target：`x86_64-unknown-linux-gnu`。
- 该原回执的 backend implementation SHA：`b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98`。
- PRICE ELF SHA：`33729b7830501b2ca66a438543a2224ef48aa9328d481c47bd8e67ba047673bb`。该回执本身是 emitted-not-executed；既有独立 qualification 文件才记录后来真实的 9,489 次调用。
- 本次读取的 `TrillionniumFoundation/Hepta` checkout HEAD：`62649f3b05e84ef1309837de52958ca6df8fb923`。读取的六份源码/说明逐字等于这一 Git 快照。
- `hepta/hia_program_native.py` SHA `6af8724c9127b1357ec1d3906f5d5e0a732736fb8f5361b0237c82612dfc592c`、`hepta/hia_agent_assembly.py` SHA `2c7c2a62ec3a118f7118bc586adc6dd53ce38c9a51f7997548a0f887c9b6f2a7`，均等于此前冻结 PRICE protocol 的指定模块 pin。

完整 backend implementation SHA 沿用原 build receipt；本次没有运行包含 native selection 的 `_implementation_hash()` 来重新生成整套编译器闭包身份。这里只声明已读六文件身份和原执行回执之间的明确对应，不把这些文件的核对扩张成另一份全后端执行资格。

## 闭集合同的直接证据

| 来源 | 已读定义 | 含义 |
|---|---|---|
| `hepta/hia_program_native.py`，46–62 行 | `WIDTHS` 为 i/u8、16、32、64 及 isize/usize；`_TYPES` 加 bool、unit、buffer/readbuf/mutbuf/chain；`SUPPORTED_OPCODES` 是整数/位/布尔/比较/内存/调用的闭集 | 不存在 f32/f64 类型或浮点算术 opcode |
| 同文件 `wrapper`，690–725 行 | 公共 scalar 参数只接受 WIDTHS 或 bool；单返回只接受 WIDTHS、bool、unit；参数经整数 GPR 搬运/normalize | “scalar C functions”不能被解释为已支持 float/double ABI |
| 同文件 `render`，728–744 行 | 逐函数/块检查 type/opcode 是否在支持集合；不在则 `E_HIA_PROGRAM_PROFILE` | 不是忽略未知浮点指令，也没有隐式转换/hosted 算术 fallback |
| `hepta/hia_opcodes.py`，16–26 行 | Core `SCALARS` / `TYPES` 也不含 f32/f64；word memory 明确是 u64 字节加载/存储 | 从 bytes 读出浮点位型不等于产生浮点语义 |
| 同文件 `check_instruction`，257–261 行 | `int.cast` 的 mode 仅 checked / wrap | 这是整数转换，不能用作 f32 rounding/conversion |
| 原 `build_receipt.json::supported_opcodes` | 列出实际该次 backend 的公开支持集合，完全没有 float/f32/f64 算术项 | 与所读源代码一致；本次没有为了证明拒绝而额外编译负例 |

Primary source：[direct backend](https://github.com/TrillionniumFoundation/Hepta/blob/62649f3b05e84ef1309837de52958ca6df8fb923/hepta/hia_program_native.py)、[opcode contract](https://github.com/TrillionniumFoundation/Hepta/blob/62649f3b05e84ef1309837de52958ca6df8fb923/hepta/hia_opcodes.py)。本结论绑定该已使用版本，不宣称所有其他 Hepta 后端或未来版本都永远不能支持浮点。

## 已有 binary64 转换组件为什么不能替代 head 算术

同一固定快照的 `docs/HIA_AGENT_BINARY64_NATIVE.md` 描述了用整数运算及有界 limb 数值实现 decimal JSON → finite IEEE binary64 bits 的 nearest-ties-even 转换。`docs/HIA_AGENT_BINARY64_FORMAT_NATIVE.md` 描述整数区间法生成 binary64 最短往返十进制输出，并明确没有浮点算术。

这些是特定软件数值组件，不是 Core 的 float 类型或 F32 点积后端。它们也不提供完整 RowLoRA 所需的 binary32 乘法、加法、积累顺序与 FP32 ABI。Python 装箱/搬运浮点 bits 的存在同样不改变这一区别。本审计没有重跑它们的历史资格。

## 对“固定 h3 的完整 RowLoRA head”的影响

固定 h3 后仍应包含 base 权重前向、实际 A3/B3 因子、scale/bias，以及真实候选分组。A3 单因子的一个标量不能替代这些步骤。当前 profile 可以承载整数实现的软件 IEEE 算法，但“原则上可以写”不是已有受审、编译并运行的实现。

若保持当前 profile，下一项数值实现至少要先声明并核对：

- FP32 输入/输出位型域、非有限拒绝、subnormal、signed zero、溢出与舍入规则。
- 乘法再加法与融合 FMA 的区别，以及 dot/reduction 的明确积累顺序；不能默认等同 Torch/BLAS 的实现。
- base/B3/bias/scale 与 A3 的真实参数来源、所有中间量的精度和运算顺序；每一部分都要参与模型身份绑定。
- 若采用流式 u64 ABI，状态计数与完整度要受界；若改用受控 byte-buffer ABI，则需要该入口的独立边界与生命周期合同。
- 固定捕获 h3 的 head 资格仍不包含 encoder、pooled/ACT 或真实 NDU 全局收益。

另一条路线是增加并单独资格化真正的浮点 Core/backend 支持；这会形成新的类型、opcode、ABI、native lowering 和源版本，不能沿用本次整数组件的资格。当前任务仅要求技术核对，因此没有实现上述任一路线，也没有把 Rust/Python 算术包装成 HIA 浮点支持。
