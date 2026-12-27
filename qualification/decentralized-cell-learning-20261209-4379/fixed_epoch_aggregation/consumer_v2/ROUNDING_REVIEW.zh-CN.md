# 原生 FP64 forward 的精确事后核对

本次固定八个 candidate × feature-domain 组合、每组合四行，共 32 个实际 native 输出。对每个输出分别读取原 artifact 的七个权重和 bias、该域原始行的七个 feature bits，以及 native 输出 bits，用 `Fraction` 恢复精确二进有理数。这里只比较已有输出，没有再次调用 native、flow、encoder 或求解器。

设真实输入位模式代表的精确仿射值为

\[
y=b+\sum_{i=1}^{7}w_i x_i,\qquad
S=|b|+\sum_{i=1}^{7}|w_i x_i|.
\]

原生代码从 bias 开始，按特征顺序执行七次乘法和七次加法。冻结的审查上界为

\[
|\widehat y-y|\le
\frac{14uS+14\eta}{1-14u},\qquad
u=2^{-53},\quad \eta=2^{-1075}.
\]

条件是有限的 IEEE binary64 最近舍入运算，不发生 overflow。每个有限单步舍入可以界为相对项 `u*|exact|` 加绝对 underflow 项 `eta`。沿至多 14 个操作传播，乘法误差因子可保守地用 `14u/(1-14u)` 上界；至多 14 个绝对项的放大可用 `1/(1-14u)` 上界。这里刻意采用保守的 14 操作界，不根据实测误差收缩容限。即使不使用这段条件性理论，已观测输出与精确有理数表达式之差及是否小于固定有理数 RHS 都是直接算术事实。

原 `FORWARD_REVIEW_PROTOCOL.json` 的文字写了 “eight source values exactly represented”。准确说法是 **15 个源 FP64 数值（7 权重、7 features、1 bias），组成 8 个仿射项（bias 和 7 个乘积）**。原冻结公式、14 个操作数、实际 verifier 对全部 15 个位模式的处理都没有改变。这是术语更正，不是阈值变化；原协议字节保留。

## 完整结果

- 32 行全部通过；两次跨版本拒绝的身份、错误类型和零 forward 也复核通过。
- 最大绝对误差：`2.6919293943156365e-16`。
- 最大 `error / bound`：`0.09587040649319879`。
- 每一行都保存精确 ideal output、绝对误差、上界与比例的分子／分母，而不仅是浮点摘要。
- 两种特征域分开核对。结果不宣称它们相同，也不覆盖 producer 原参数等价门的 `FAILED`。

核对器源 SHA256 为 `5f235ec88697b7bc5a96f445d53f6885ad9ce05b8bd79905e7f8c9b9e5c552b5`。它同时检查原 evidence manifest、每个 frozen request、candidate-source / feature-source 原字节哈希、输出 row IDs，以及输出 JSON 数值与输出 bits 是否一致。一次执行墙钟约 0.00562 秒，只是本地 32 行纯算术复核的记录，不能外推为在线训练或完整模型性能。
