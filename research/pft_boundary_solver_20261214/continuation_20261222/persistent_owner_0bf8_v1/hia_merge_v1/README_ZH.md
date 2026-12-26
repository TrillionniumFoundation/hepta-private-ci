# 两个 owner 的 F64 合并：当前 HIA 能力阻塞证据

## 结论与范围

截至本次只读核验，**当前可调用的 HIA 原生入口不能直接实现本实验的 binary64 梯度合并**。这不是数学上不可计算的结论，也不是对整个 HIA 语言的价值判断；缺口是已注册数值类型、指令及公开 ABI 中没有 F64 加减乘语义。本目录没有编造 HIA 源码、编译产物或数值测试成绩。原 owner 科学协议与源文件未改。

核验分开了两个版本：已安装工具服务登记到 primitive v8；实际 GitHub Hepta main 在观察时为 `1e72dae6b52f52ff2fe67fdc3dbd02d76e54fcfa`，源码登记到 v9。v9 新增的是固定宽度 u64 字节装载／存储，仍没有浮点标量或浮点算术。不能把服务 v8 的范围误称为仓库最新版本，也不能把 v9 的 64 位字传输视为 F64 运算。[S1–S4]

## 当前确实具备什么

| 依据 | 实际支持 | 对本任务的含义 |
| --- | --- | --- |
| 已安装 backend profile [S1] | `hepta.hia.program.direct-linux-x86_64.v1`，整数／布尔标量输入，至多一个标量／unit 返回；x86_64 Linux | 可以表达有界整数标量核；没有已登记的浮点数值 ABI |
| 已安装 v8 完整 opcode catalog [S2] | 50 条指令；标量仅 i/u8/16/32/64、isize/usize、bool、unit；资源为 buffer/readbuf/mutbuf/chain | `int.add/sub/mul/div` 与位运算的语义是整数，不包含 IEEE binary64 舍入 |
| 当前 main 的闭合类型／指令源 [S3、S4] | `SCALARS = frozenset(WIDTHS) | {bool, unit}`；v9 增加 `buffer.load/store.u64.le/be` | 新版仍只把 64 位字作为整数或字节处理 |
| Core 语言的 calls 合同 [S7] | 只能调用静态命名的模块内函数；没有 foreign calls 或间接函数指针 | 不能假装通过已有通用 FFI 调用未登记的 C 浮点函数 |

本包保留 [S1] 完整原始合同和 [S3] 完整原始源文本，并核验前者 SHA-256 与后者 Git blob 身份。其他 source IDs 是已读取文档的精确定位与摘要，不冒称在本包保留了那些文档的完整原始字节。源码快照仅作文本证据，不执行或导入。

## 一个已经运行过的原生 PFT 例子

`gate128.hepta` 是真实直接 HIA 机器码函数：两个 little-endian int16[128] 输入，计算 checked int64 的平方距离，并与 int64 半径平方做严格比较。其显式借用字节 ABI 将每个 readbuf 展开为 `(pointer, uint64 length)`，再加半径整数；返回 uint64 的高 32 位是 ABI 错误，低 32 位是 Core 结果。其整数和上界为 `128 × 65535² = 549739036800 < 2^40`，已有独立资格检查。[S5]

这证明一个有界整数数值子核及其借用缓冲区路线已经存在。原报告明确没有实现 F64 几何门、softmax、反向传播或 FBSDE。不能在本实验中把量化整数 gate 当成保持 F64 轨迹的梯度加法器。[S5]

另一个易混淆的名称是 `wsp_hia_f64_primitives_20261221_0b80`。其两个原生函数接收六个 u32，分别检查原始浮点字的身份／有限指数位，以及文件和张量范围；报告明确没有模型前向或梯度步。这是 F64 **位模式检查**，没有 F64 加乘。[S6]

## 真正需要保留的数值合同

原实验只有两个 owner，参数为 8×12 共 96 个系数。每份梯度已经使用全局训练与保护权重，合并时不能再平均、按 owner 重新归一化，或把正则项加两次。固定 μ=1 与固定步长都来自上层已冻结协议。

对于 persistent/restart arm，每个元素的准确顺序是：

```text
r    = RN(mu * B[j])
s0   = RN(r + G0[j])
s1   = RN(s0 + G1[j])
d    = RN(step * s1)
next = RN(B[j] - d)
```

这里 RN 指每一步单独 binary64 最近偶数舍入；禁止 FMA 合并和重结合。必须明确次正规数、FTZ/DAZ、非有限输入或中间值的错误行为，以及输出是否会部分改写。这一顺序来自 `run.py` 的 `aggregate` 与随后固定步长更新。它没有声称与 central arm 的不同归约次序逐位一致。

期望输入 ABI 至少要能承载三个不可变的 96 元素 binary64 数组 B、G0、G1，原样传递 μ 与步长，并把输出写入不重叠的有效存储。**这只是所需合同，不是一个目前已被 HIA 接受的签名。** session、round、model、payload 和恰好两个 owner 的唯一性仍由现有协调协议先行核验；数值核不能替代它。

## 关闭这一阻塞所需的实际证据

需要先出现可读取、可准入的 binary64 数值指令与对应舍入语义，以及具体目标的数值／缓冲区 ABI；再把上述有限函数写成受支持的 HIA，而后冻结源码、ABI、后端、输入、判定阈值与比较次序。只有在独立每步舍入 oracle、实际原生输出、越界／别名／错误路径和完整成本回执都齐备后，才可认定该路线在此任务上关闭。

本目录不通过实现通用软件浮点、偷偷调用 C 后端或改用整数结果来把原 F64 任务标成完成。**单独的固定点近似研究可以使用已支持的整数指令**，但必须另立协议，证明溢出界和量化误差包络，并明确其结果不保留原 F64 运算轨迹。

## Source IDs

- [S1] 已安装 backend artifact：`a-b6653ec8d54e4cc5a50cb5fe379c91aa`；URI `hia://artifacts/2dcefa4235bf49f29a06f7202e44f860`；SHA-256 `8014880ee9d746896b56ca255831d2722a47cc2a93364eb5a5ef70e4bad6c8ee`。完整副本：`evidence/installed_backend_profile.json`。
- [S2] v8 catalog artifact：`a-e05c9d7d20234f35b69dea7d5332d3bf`；URI `hia://artifacts/ab24362f30c74e1984114accf9b6b5e2`；SHA-256 `1b2680291060df62d51179b38628fbbc9e7a1af30e17990e4e120502af2b5d32`。内部 catalog identity `ca5e51df74cd7cc7ad8eeb1354c98a403f1278a115c9016ccb88ca0a627f7f10`。
- [S3] [Hepta hia_opcodes.py](https://github.com/TrillionniumFoundation/Hepta/blob/1e72dae6b52f52ff2fe67fdc3dbd02d76e54fcfa/hepta/hia_opcodes.py)，Git blob `16dd0f0eb9c7d69cc0bbccc64ec28d4d85f58cf5`。完整副本：`evidence/hia_opcodes.py.txt`。
- [S4] [Hepta hia_schema.py](https://github.com/TrillionniumFoundation/Hepta/blob/1e72dae6b52f52ff2fe67fdc3dbd02d76e54fcfa/hepta/hia_schema.py)，Git blob `3454d218e6d7a6bf0e2c3819f0ff750a4e53f16b`。
- [S5] [PFT gate128 能力与证明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b4289a7a16c664519d00f005fd2f8836020f1f94/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/local_parameter_field_v1/native/PROOF_AND_SCOPE_ZH.md)，Git blob `effe62f140079b629b94d96b67199c90e15e272e`。同目录 `gate128.hepta` blob `a2d1ba6b427cbbb59670aefc3c5755382d31f0ea`，源码 SHA-256 `9e18df2883f95c6a0bc8fc4153c753768e2e0693f72cea08cc9a35de24d2fad1`。
- [S6] [WSP F64 原始字与范围检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/research/wsp_hia_f64_primitives_20261221_0b80/README.zh.md)，Git blob `5dda45ba44983f0f9006e3604ded646573b0bac2`。
- [S7] Core-language artifact：`a-42d313f951b743199c47536700624854`；URI `hia://artifacts/c1f69430989a4e86b28297c8b315a2ba`；SHA-256 `3f273509a0c488fd98889cb446a795f03cd30a9b05b7832f5eb45151429fea65`。

服务安装身份：catalog `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`，backend `929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe`，worker `7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642`。核验日期以用户时区 America/New_York 为 2026-12-22；版本观察 UTC 2026-12-23 01:13:08。
