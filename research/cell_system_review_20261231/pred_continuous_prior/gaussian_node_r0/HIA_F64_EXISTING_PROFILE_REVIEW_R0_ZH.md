# Gaussian PRED 后继 HIA：现有 binary64 路径的只读审查 R0

## 结论与范围修正

固定 Hepta 安装 `4959d90065628ef211531e7272e74d4f980d11b3` **没有通用 Core F64 标量或浮点 opcode，但已经包含两个显式选择的 binary64 研究 profile**。因此，“该安装完全没有 F64 能力”过宽，应以本句替代。本次另固定读取的 Hepta main 为 `1fe82d439c037ae4895b3fe317e331fb77c6462e`；其通用 opcode 表和两个研究 profile 仍有相同边界。没有修改任何安装、源码、门限或既有执行身份。

现有两 profile 可以为新 Gaussian profile 提供真实的 RNE 加法/乘法实现与完整机器字节核验先例；它们不能直接接收新的 2×33×33 状态更新、二叉归约或除法，也没有在本次通用 HIAAgentService 的上下文接口中暴露一个可直接启用的 `binary64_sse2` 参数。本次只读审查的 compiler/VM/native/model 执行均为 0，不能将库中资格声明或原整数 count 的实测记作新 Gaussian 资格。

## 1. 通用 Core 确实仍是整数类型系统

[hia_opcodes.py，固定 4959](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_opcodes.py) 的 blob 为 `16dd0f0eb9c7d69cc0bbccc64ec28d4d85f58cf5`；当前 main 对应文件逐 blob 相同。其 WIDTHS 为 i/u8、16、32、64 与 isize/usize64；SCALARS 只再加入 bool、unit。word memory 只有 `buffer.load.u64.le/be` 与 `buffer.store.u64.le/be`。

[Core runtime](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_program_runtime.py) 以整数读取/写回这八个字节，未提供通用 float 加乘分支。u64 可以装载 binary64 **位模式**，但这不使整数加法成为 IEEE-754 加法。类型/操作检查实际消费同一张 opcode 表；不能凭源里的函数名 `add64` 或 `f64` 推定新增了原语类型。

## 2. 已有 scalar profile：真实而严格封闭

[hia_binary64_profile_dispatch.py](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_binary64_profile_dispatch.py)，blob `aa7342c2bb00507b78a2de7d6bd828045e555d35`，仅接受两个完整字符串选择。其一为 `r50-scalar-rne-canonical-v1`。

[hia_binary64_sse2.py](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_binary64_sse2.py)，blob `c50907a20b62197ae537b2d82f99da151119a9d0`，有以下实际合同：

- 输入为两个 u64 binary64 位模式，输出为一个 u64 位模式，公开导出严格是 `add64,mul64`。
- 先重验 VerifiedProgram，再要求**完整 canonical graph** 等于固定软件参考；不是只匹配函数签名或局部函数体。
- 固定参考源码 [hia_binary64_r50_reference.hepta](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_binary64_r50_reference.hepta) 的 blob 为 `7f6fa63152d6fcc4866b547e674c02983527e684`，源码 SHA256 固定为 `84d11836231c5d07eed4fb1ccd029e48d4c9b8d7981f9503511b8b7626b637ae`，是由整数 Core 表达的软件 binary64 参考。
- 机器叶子保存 MXCSR，临时装入 0x1f80，执行恰一条 ADDSD 或 MULSD，再恢复原 MXCSR。合同要求 RNE、FTZ=DAZ=0、渐进下溢、无 FMA/重结合，NaN 结果规范化为 0x7ff8000000000000。
- 完整机器模板、唯一可执行区、符号与布局、无未计文本和无外部算术导入均检查。它没有宣称普遍机器精化证明。
- scalar profile 拒绝 foreign-buffer exports、machine plan、scan profile 以及其它正在选择的 native owner。它不能接受“原 reference 再追加 Gaussian 函数”的图。

这些合同与根代理固定二叉归约要求的单条加法语义相容；相容是复用依据，并非此处已经执行或已经完成 Gaussian 组合资格。

## 3. 已有带帧 GEMM profile：不是任意 F64 算子

另一选择 `r50-gemm2x128-f32lifted-rne-v1` 的实现为 [hia_binary64_gemm.py](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_binary64_gemm.py)，blob `45ed5eec86212c312e9d140aee6978f3bfe340c3`。

其完整 Core v9 图也必须等于单一固定参考。借用缓冲区导出仅 `r17_gemm2x128`，最大 extent 1 MiB；几何为两行、K=128、1≤N≤512。Core 保留循环、地址/字节守卫与输入域检查，只把两个明确的内部 scalar 函数换成已有 SSE2 叶子。操作数必须是**有限 binary32 精确提升到 binary64**；乘后加次序固定为 K 的顺序，非有限结果拒绝。

Gaussian 的一般 binary64 节点、权重和归一化质量不满足这项 binary32 提升域；2×33×33 后验推进与固定二叉归约也不是该完整 GEMM 图。因此不能直接换一个导出名或把节点降成 F32 以借用既有资格。它可复用的是完整 Core 匹配、内部 ABI 适配、借用缓冲区守卫与机器字节检查的架构。

## 4. 真实编译入口与现有服务边界

[hia_program_native.py，4959](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_program_native.py)，blob `505343fd31b49fedcd1278fff05cd25532f0dc4f`，正式 `emit_program_machine(...,binary64_sse2=...)` 与 `compile_program_machine(...,binary64_sse2=...)` 已具备显式库级入口。当前 main 对应文件 blob `0162b2d636d90d2c54dcf109e381c425b0f42bfc` 仍有这项分派。

但本项目原资格使用的 [HIAAgentService，4959](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_service.py) blob `ef2f0824f0dff0f853068f4c3523376396cfcd8a` 的 `_compile` 只传 machine_plan 与 foreign_buffer_exports；inspect 与相关重发射调用也没有传 binary64 选择。完整服务源码没有 `binary64_sse2` 字段。原 [公开工具目录](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/docs/HIA_AGENT_NATIVE_TOOL_CATALOG.json)，blob `4a1d8df02cb007f3ecd8ddeb261a2ce5ccbc5957`，同样没有此参数。当前固定 main 服务 blob `bc5ff81a47e0b10070f3712941a15d4ff9af8d57` 的 `_compile` 亦保留该边界。

所以库级显式编译已有实现，并不等于已有一个可直接用原服务 context/evaluate/adopt/OwnedSlotLeases 完整接入的新 Gaussian profile。若要沿原持久 code owner 接线，必须明确 producer/profile/receipt 身份、验证与执行分派；不能绕过服务生成原本未签发的 admission 或采用回执。

## 5. 对根代理 pairwise 设计的独立静态结论

已全文读取根代理 HIA_PAIRWISE_PROFILE_DESIGN_R0_ZH.md 的原正文，冻结 Git blob 为 `89863f9ab4bcafbd81ec3f0983d4725396ccedae`。它是根代理的独立设计，本审查没有修改该原件。

在固定相邻二叉树、奇数末项直接复制、每条加法均满足 RNE/渐进下溢且中间值有限的前提下，n−1 次加法、最长 ceil(log2 n) 层以及 2178 项的 γ12 界成立。对两个 binary64 数的精确和，若结果为次正常数，它是 2^-1074 的整数倍并在可表示范围内；这解释了该加法步骤无额外次正常舍入项，FTZ/DAZ 则不满足前提。

把 σ=γ12 代入共同归一化公式时，归一化质量界不需要逐步累乘独立质量误差。对 k≤2，AB=(1−u²)^(k+1)/(1−σ²)≥1 的给定理由成立，所以 A+B≥2 能覆盖双向有符号求和误差。累计 evidence 仍须保留公共因子消去，不能另乘逐步归一化误差。本人未重跑根代理已经保存的有理 checker，也未执行滤波器。

该设计还需要**归一化除法**。现有 scalar profile 只有 add/mul，没有 div；减法可在合法域通过翻转符号位后 add 表达，但这也必须在新完整图和异常域中明确。不能宣称仅靠既有两个叶子已经实现整个节点 step。支持权重乘积、预测混合、固定归约、除法与更新的完整图和拒绝合同仍待编写。

## 6. 最小后继路线

最接近现有架构的候选是一个独立的、完整图匹配的 Gaussian 数值 profile：保留整数 Core 的字节布局/域守卫/版本/commit marker；复用原 add/mul 软件参考与已核机器叶子；另冻结除法或明示的等价归一化实现，并核二叉树的每条操作。此路不要求先添加通用 Core F64 类型，但仍需要新 profile、实现身份、完整输入域、编译/VM/机器码/全帧资格和原 code-owner 服务接线。

另一条可研究路线是全部软件整数 binary64 或有界定点核；它们分别需要实际 VM 步数上界或精度/动态范围证明，不能为通过既有 10M 门而跳过参考，也不能把定点误差默认为原 F64 语义。此处不选择或执行新路线，等待当前 host R1 门终态及根代理的独立实现范围。

本审查没有把 ClockOrgan 的 Python/NumPy 状态实现自动归为通用 HIA F64，也没有对其它未定点读取的版本作全局否定。现有专门 binary64 profiles 的来源已经明确；未来报告应同时写清通用 Core、软件位模式参考、显式 native specialization 与真实消费者这四个层次。
