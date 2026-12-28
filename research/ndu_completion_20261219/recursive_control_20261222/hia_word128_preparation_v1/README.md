# HIA Riccati 多字原语：范围证明、参考实现与后端接入

固定 HIA 父提交：`e8e4620c38ddad64a57a8fc54aed027fb85b82b7`。本目录保存原始源码读取、数学证明、可复核参考及发现后的修订。

## 已完成

- 八个 16 位 limb 表示 unsigned 128-bit；加法、乘法、受限商余和向上取整均给出不变量与范围界。
- 乘法列和严格小于 `2^35`；受限除法分母 `0<D<2^90`，128 次 restoring division 的余数移位严格小于 `2^91`。
- Riccati/Q48 的具体分子、分母、尾项和包含端点的结果界逐项绑定。
- 原参考的稀疏数组校验漏洞已实际复现并保留。改为逐索引检查后，539 项回归通过；其中十项是非法输入拒绝。
- 固定父源码支持 u64 算术、闭合 SSA 循环和 borrowed-byte ABI，可以据此构造独立候选。

## 文件与复核

| 文件 | 内容 |
| --- | --- |
| `PROOF.md` | 代数不变量、数值范围、修订说明 |
| `REFERENCE_BODY.js` | 通过 `new Function(source)()` 执行的完整参考与校验函数体 |
| `RESULT.json` | 修订后的全部 539 项结果 |
| `SPARSE_INPUT_FAILURE.json` | 原版稀疏数组输入被错误接受的实际反例 |
| `REFERENCE_V1_ORIGINAL.json` | 原 535 项版本及原始来源完整保留 |
| `CAPABILITY_SOURCES.json` | 固定父七份源码、原始读取记录和研究报告 |
| `CAPABILITY_REVIEW_ZH.md` | 后端能力与证明边界 |
| `ROOT_SOURCE_REVIEW.json` | 独立源级审阅及剩余资格要求 |

`RESULT.json` 的通过结论属于 host 整数参考。新 HIA 程序尚待编译、原生向量和 ABI 验收。旧 SafeCore 的 acyclic、64-operation profile 不覆盖这个循环核；原 actor 的速度也不能归于 Riccati 计算。

下一步在隔离候选中逐字验证输入并保留 overflow、zero denominator、quotient range、outward rounding guards，绑定实际机器码及编译器选择，再对原生结果进行独立比对。
