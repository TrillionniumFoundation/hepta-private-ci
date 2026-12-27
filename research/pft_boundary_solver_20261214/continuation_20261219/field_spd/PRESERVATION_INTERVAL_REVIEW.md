# 保留可行区间：独立审阅

日期：2026-12-19（America/New_York）。

**结论：可作为固定方向的一维浮点诊断组件入库。半空间求交、非 writable 竞品压缩和输入范围处理正确；本次未发现需要修改求解核心的实质问题。它不提供严格实数区间证书，也不代表新的模型质量或部署保持结果。**

## 1. 区间代数

对每个保护行、父唯一 winner `c` 和竞品 `j != c`，条件为

\[
a_{ij}\alpha\le b_{ij},\qquad
a_{ij}=h_i(\delta_{0,j}-\delta_{0,c}),\quad
b_{ij}=z_{i,c}-z_{i,j}-2\epsilon_i-\tau_i.
\]

`a>0` 给上界，`a<0` 给下界，`a=0` 直接检查 `b>=0`，再与 `[0,1]` 求交。代码没有把负 `b` 裁成零，也没有用近零容差删除小斜率；因此保留了“零更新不满足，但增大 winner margin 后存在正下界”的情况。独立检查得到相应示例区间 `[0.5,1.0]`。

求交只针对已指定方向 `Delta=alpha*Delta0`。该方向上诊断为空，不证明完整高维更新空间不可行。代码也不选择最优 alpha 或计算 CE。

## 2. 最大非 writable 竞品压缩

所有非 writable 列的更新均为零。因此对固定行，它们共享系数 `a=-winner_shift`，而最严格右端由最大的非 writable parent logit 给出。每行使用统一 epsilon、tau 时，这一压缩与逐项保留该组的实数半空间完全等价。

实现明确从非 writable 组中排除 winner 本身；winner 不可写时其 shift 取零，其他不可写竞品仍形成必要的静态约束。独立检查确认，这种静态竞争条件可以使区间为空，即使某个 writable 竞品正被降低。完整 writable 情况、类索引的原始列顺序、空 writable 集、单类别词表及 losing-class ties 均有明确处理。父 winner 在 binary64 转换后并列则拒绝，没有临时引入 tie-breaking 规则。

## 3. 浮点边界必须保持当前限定

代码拒绝非有限输入/中间量、无效形状和索引；使用补偿求和，避免计算不必要的溢出商，端点出现负的重算 slack 时最多向内移动四个 binary64 值，再检查最终端点。未解决的算术问题明确拒绝。

这些措施仍不是向外舍入或完整误差包络。本审阅独立核对了具体例子：`h=[[1]]`、`z=[[2,0]]`、`writable=[1]`、`direction=[[10]]`、`epsilon=0`、`tau=1` 返回上界 `0.1` 和浮点 slack `0`；但对该 binary64 数字作精确实数解释，

\[
1-10\,\operatorname{Fraction.from\_float}(0.1)
=-\frac{1}{18014398509481984}<0.
\]

原因是端点检查中的乘法已舍入。作者已将该例加入 README 和第 21 项回归，并保留 `scope="floating-point diagnostic"`、`rounding_certified=false`。因此不能把非负浮点 slack、向内移动或数值空区间升级为严格实数可行/不可行证明。

epsilon 必须是调用者已确定、对整个 `[0,1]` 有效的固定行预算。该函数不能验证预算是否包含输入转换、点积、安装及父/候选前向误差；旧候选的 FP32 安装误差不能直接转用于新的 alpha。

## 4. 验证与身份

本审阅逐项阅读核心、完整词表 Fraction oracle 和边界测试，并单独执行了三个小型本地检查：正下界、不可写静态竞品和上述 `0.1` 端点例。没有加载 NPZ、访问远端、调用模型或读取 final 面板；没有重复作者刚完成的整套测试。

已读回并核验作者保存的源码绑定测试回执和日志：**21/21 项通过，含 96 个固定的小型完整词表 Fraction 对照例，0 failures、0 errors、0 skipped**。回执的执行前后源码摘要相同。此前路径重复导致的首次导入失败和 20 项开发测试结果也保留在回执中，未改写为科学运行成功。

| 对象 | SHA256 |
|---|---|
| `preservation_interval.py` | `30e5032e9d27e6a3e069a1a78557a459560fa45c50554721cdc4af35d7967d5a` |
| `test_preservation_interval.py` | `3537874d54e5edc1554770f398f475130f28674b74bd6cb18ed0b0479b97106a` |
| `PRESERVATION_INTERVAL_README.md` | `72a4f12cf1db07fd815bfbfe11b1d3080d6a2a61dd04867f296a201c7a7c0d8d` |
| `PRESERVATION_INTERVAL_TEST_RECEIPT.json` | `db5039d05fe9da440f9e93a16ac4bfbad29545e9ac88c902c892ec68bb66ce18` |

这次关闭的是局部约束构造及其数值边界说明的实现缺口。实际缓存的重新读回、有效部署误差预算、后续 CE 选择、独立留出质量及去中心化效率仍需各自证据。
