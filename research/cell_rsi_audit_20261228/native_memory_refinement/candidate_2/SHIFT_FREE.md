# 无移位候选：保留首次拒绝后的新冻结阶段

候选 1 的 62-op Core 已被接纳并生成真实 ELF，但独立 supplied-ELF 检查返回 `unsupported`：`E_HIA_SAFE_CORE: operation lies outside Safe Core: int.shr.checked`。该原结果、原 Core 和原 ELF 保留，不改写为成功。本候选使用同一已发现的严格验证配置，改变的只是新增候选自己的等价表达式。

对任意 u64 状态 `s`，令 `w=((s>>16)&65535)`。逐位恒等式给出 `s & (65535<<16) = 65536*w`。因为 `0 <= w <= 65535`，这个乘积在 u64 内精确，乘以正数 65536 保持比较次序。因此检查 `w==0`、`w<=4096`、`w>=61440` 可以分别替换为对未右移的掩码字检查 0、`4096*65536`、`61440*65536`。有效位与旧状态其他准入条件原样保留。

写入槽 1 时，`bits=payload&65535`，所以 `bits*65536 < 2^32`。`int.mul.wrap(bits,65536)` 的模 2^64 结果在全输入域与精确左移 16 位相同，不发生数值回绕。这也消除了全部 checked arithmetic，函数可声明空 effects。所有候选计算现在只用常量、位运算、unsigned 比较、Boolean 运算、select 和一项 wrapping unsigned multiply。

上述替换对任意四个 64 位入口字保持返回值；它不依赖于提前假定状态或 payload 合法。结合上级 `THEORY.md` 的完整非法输入分析，它桥接到旧 signed Core 的 two's-complement 位入口语义。工具实际的机器精化结果仍单独报告；这段推导不代替对新 object/final ELF 的检查。

这是源表达式的合法调整，不修改 verifier、证明域、checker、求解预算、非法输入规则或生产选择。没有重训、生成新测试总体或把有限回放改叫全输入证明。
