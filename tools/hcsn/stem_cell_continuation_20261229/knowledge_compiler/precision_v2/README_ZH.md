# 独立 Q38 系数与行残差的 HIA 原生 primitive

本目录提供新的 `positive_affine_carry_q38` HIA Core、直接机器码 ELF 和受检查的
Python FFI。原先的 Q24 HCSN 源码与 ELF 保持冻结；不能把旧核重新标记为高精度核。
状态仍为 Q24；本版本提高的是系数精度并显式保存每个输出坐标的整除余数。

## 明确接口

```python
from knowledge_compiler.precision_v2.native import CarryNative

native = CarryNative("knowledge_compiler/precision_v2/native_v1")
next_state20, next_carry20 = native.step(inputs32, coefficients20x5, carry20)
```

三个参数必须是整数数组。`inputs32` 包含旧状态 20 项和额外输入 12 项；本 primitive
不硬编码每项的心理学或物理含义。外部 HCSN 参数 profile 决定前 8 行的四路 b/ready
更新及后 12 行记忆。系数每行为 `[col0, col1, c0, c1, c_constant]`：前两项索引只读
输入，后三项是非负 Q38 整数，行总和不大于 S=2^38。Q=2^24。

每行在原生内计算：

\[
z=c_0 x_{col0}+c_1 x_{col1}+c_{constant}Q+r_{old},\qquad
x_{new}=\lfloor z/S\rfloor,\qquad r_{new}=z\bmod S.
\]

所有行只读取不可变的旧输入快照，输出和 carry 写入各自独立缓冲；因此没有先更新
b 再误用新 b 更新 ready 的顺序污染。wrapper 为每次调用复制 private buffer，调用
者传入的数组不会被原地改变。函数一次真正执行 20 行 HIA 乘加、除法和余数运算。
宿主仅检查输入范围／形状、准备整数数组和解码输出，不替原生核计算状态答案。

对 x∈[0,Q]、r∈[0,S−1]、c0+c1+c_constant≤S，有

\[
0\le z\le SQ+S-1=2^{62}+2^{38}-1
=4611686293305294847<2^{63}.
\]

因此所有非负部分和均在 i64 内，输出仍满足 x_new∈[0,Q]、r_new∈[0,S−1]。
Core 使用 checked i64 运算。无效索引、负系数、超行预算、状态／carry 越界、
非整数和形状错误在 wrapper 调用 native 前拒绝；裸 C ABI 调用者仍须满足缓冲寿命
与独占访问假设。

## 版本身份与已有验证

```text
固定 HIA compiler: 11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc
Core SHA256:        43451218763fe076d5b5f19b37c80377fbaed1505c91066d36e90c5d1b807928
ELF SHA256:         15d1b97bc7adc7130ccf23069544a500a2bcd6894083ac5fcc0183c78d5ebcda
ELF bytes:          13736
```

`native_v1/build.json` 是构建时记录，其 `native_emitted_not_executed` 只描述发射时刻，
没有事后修改成声称执行证明。`smoke.json` 记录此模块最早的三步实际原生执行：
针对一个微小增量，状态产生 1、1、2，行残差连续保留。

独立兄弟模块 `quantization_stall` 随后使用这份未修改 ELF 完成更广资格，真实记录位置
与 SHA256 在 `INDEPENDENT_QUALIFICATION_LINKS.json`。其 `q38_run_v1/RESULT.json`
记录 807 个点位／边界／dt 案例的 32280 个 state/carry 整数完全一致；
`q38_long_v1/RESULT.json` 记录 100000 步原生、任意精度 Python 与 checked-i64 Rust
的 4000000 个整数一致，以及 200000 个原生输入／输出摘要的独立核查。
另起进程从第 50000 步 checkpoint 恢复，再实际执行 50000 次，全部 2000000 个
state/carry 整数与不中断序列一致。合计 150807 次新 HIA 调用；这些数字来自独立
资格结果，而非把三步 smoke 推广为长程验证。

carry 是真实状态的一部分。只保存 20 个 Q24 投影并在恢复时清零 carry 会改变未来
轨迹；独立模块保留丢 carry 的实际反例与完整 checkpoint schema。此目录没有把
该研究 schema 偷换成生产 owner/journal，也没有改生产 Rust V1。

误差界必须由使用的递推结构证明。一般非负 20 行仿射输入并不自动满足所有坐标
小于 1 LSB 的全时误差界。独立 HCSN 三角结构分析给出：相对**相同固定量化算子**，
ready／memory <1 LSB，耦合 b <1+g/(1−a)≤2 LSB；另有合法 profile 在第二步 b
误差约 −1.008111 LSB，否定耦合状态普遍 <1 的说法。系数量化误差、连续物理模型
误差、反馈改变系数的闭环稳定性是不同问题；本 native primitive 和有限一致性测试
没有证明这些更强命题。

## 构建与范围

`native.build(output_dir, compiler_checkout)` 验证 compiler commit 和 tracked hepta/docs
未修改，然后使用该版本 HIA verifier／direct-native emitter 与系统 linker 构建。
`core.py` 复用 `fused_v1/core.py` 的 Core 结构助手，既不改该模块也不修改编译器。
导出维持既有单缓冲 1 MiB ABI 限制。构建是整数程序编译，训练步和 backward 均为 0。

本模块交付原生 primitive；生产注册、混合内核调度和 owner 持久化由其他工作单独
处理。这里不声称一般闭环稳定、全语言后端形式化正确或通用认知能力。

## 宿主 guard 的独立第二版修订

长程资格完成后的审查发现一个真实输入漏洞：原 wrapper 在检查 dtype 前先调用
`np.asarray`，混合 `True` 和整数的 Python list 会被 NumPy 统一转换成整数，
因此 pure-bool 数组虽被拒绝，mixed-bool list 却进入了 FFI。两次真实反例保存在
`host_guard_v1/MIXED_BOOL_GUARD_COUNTEREXAMPLE.json`。旧源码、README 和当时
allowlist 完整留在 `host_guard_v1`，不会覆盖此前资格绑定：

```text
旧 wrapper SHA256: a16454294410d5e0d5ffcc6b043cd5ac33baf5f9e8f56f415d02b56e1ddffd74
新 wrapper SHA256: f187d06ce95a2a2bae4d6a7ce07e01b5f56a3992f32ac9966525d4e7da85eb6b
```

现在先保留元素类型，逐元素排除 Python／NumPy bool、非整数和 i64 越界，再转成
原生整数数组。这是宿主 admission 修订，HIA Core 和 ELF 完全没有变化。
若调用者在调用 API 以前已经显式把 bool 转成整数 ndarray，接口只能看到其最终
整数值；这个 guard 不声称逆推出已丢失的原始类型。

`host_guard_v2_run/result.json` 记录 12 个无效案例全部在 0 次 FFI 下被拒绝；
128 个固定随机整数案例加 4 个边界案例，旧 wrapper、新 wrapper 与独立任意精度
公式的 5280 个 state/carry 整数完全一致，且原生输入／输出摘要逐条相同。
旧、新 wrapper 各实际调用 ELF 132 次。807／100000 步旧长程结果继续绑定旧源码，
新 guard 只主张这次独立准入回归及有效整数等价，不将旧长程运行冒称使用了新源码。
