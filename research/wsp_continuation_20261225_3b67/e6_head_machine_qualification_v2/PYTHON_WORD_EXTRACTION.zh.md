# 原字提取与另加的舍入项

状态：资格准备，0 探针、0 12-method fixture、0 模型执行。本说明补充原已冻结机器包络，不修改其源码或数学域。

## 原实际词的提取条件

`enclosure.py` 直接接收有限 binary64 原始 bytes，逐词解码成 Fraction，不先做 Python 浮点减法。来源条件要求这些 bytes 就是目标运算保存的实际词；来源未经认证时，仍只能给数学程序的条件结果。

若真实原 score 为 s0，而提取器转换后保存成 \(\bar s_0\)，定义提取误差 \(\xi_0=F(\bar s_0)-s_0\)。检查器计算的是 \(\bar e_0=F(\bar s_0)-F_0\)。真实新原 score 的变化应写成

\[
s_1-s_0=D+e_1-\bar e_0+\xi_0.
\]

若新 score 也经过有损提取，记录差还要加 \(\xi_1-\xi_0\)。原字身份或另行证明的提取误差界，才能让这项为零或受控。短 decimal 文本、降精度数组、扩展精度再转 double 不能无声明地套用零提取误差；hidden 的有损提取也必须另计与权重的响应误差。本切片没有实现这些额外界，不授实际环境资格。

合成探针只用七个预声明有限64位模式，经 `struct.unpack('<d', raw)` 得到 Python float，再 `struct.pack('<d', value)` 比较全部8字节；同时用 `Fraction.from_float(value)` 与独立有理预期比较。signed zero 的符号由原字比较保留。Python 官方文档说明 struct 的 d 使用 binary64 编码；Fraction 的 float 构造表示已有浮点值，不是期望的十进制实数。

- <https://docs.python.org/3.12/library/struct.html>
- <https://docs.python.org/3.12/library/fractions.html>

七例不是实际 NumPy 数组提取，不是任意生产 dtype 的资格，也不把本机 metadata 当成通用运算证明。

## 一次单列的宿主浮点差诊断

固定 `new_word=3ff0000000000000`，`old_word=bc90000000000000`，对应1与 \(-2^{-54}\)。保存词的精确差为 \(1+2^{-54}\)。预声明宿主 subtraction 观测结果为词1，其额外舍入项为 \(-2^{-54}\)。观测不符则资格失败，不能更换 profile 或改 expected。

这个 subtraction 是单列的宿主合成诊断，不进入包络检查器的数值输入，不计入其213次参考函数入口，也不是实际模型调用。检查器仍使用 Fraction 精确差，实际 NumPy/BLAS 注册表仍为空。

## 精确计数口径

预期12方法共61次被跟踪的顶层 API 调用：27次 head review、4次单独 argmax、2次顺序参考等。全部层级的 `round_fraction` 入口213次：208次有限返回、3次 RNOverflow、2次输入合同拒绝。两次顺序参考合计194次 RN，其余尝试数值舍入17次，合同拒绝另列。嵌套统计不能相加当作互相独立的工作量。

三行291 RN 是包络证明描述的程序量；三个成功的包络 review 不会执行873次参考 RN。driver 会按每个顶层调用保存嵌套计数。Python 提取探针另列7次原字往返（7 unpack/7 pack）、另2次 unpack、1次 subtraction和1次结果 pack。

负例包括 actual scope、自报 verified、FMA/FTZ/额外精度/不同归约、bool 类型混淆、NaN/Inf、改动 hidden/保护词、错误 extent、非法 mask/target、源身份不符及保守有限门未证。拒绝不授 quality、adoption、rollback 或实际 profile 权限。
