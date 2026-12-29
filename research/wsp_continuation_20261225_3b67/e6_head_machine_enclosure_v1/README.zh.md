# E6 147 头部机器算术：准备交付

本目录补充原 E6 零保持证明缺少的机器算术层。它已经准备源码、完整条件证明和12类独立合成样例；**样例、参考 RN、模型、Core 和 native 均未执行**。只完成 AST parse、源字节复制核验和清单冻结。

核心结果是把原实际输出词的误差保留下来：若精确保存参数的理想输出为 F0/F1、原实际词为 s0，则 `e0=s0−F0`，新输出变化为 `D+e1−e0`，其中 `D=F1−F0`。有向区间 `[-E−e0,E−e0]` 同时包含写入后的真实参数差和新运算的舍入误差；计划 delta 的吸收误差另外精确报告。

`enclosure.py` 只接受一个完全规定的顺序 RN64 数学程序：48个独立乘积逐项左折叠，再单独加 bias。它用 Fraction 推导有理包络，允许渐进 subnormal，明确 signed zero 和最近偶数中点；有限性充分条件失败只报未证。对低索引对手要求严格胜出，对高索引对手允许平分。

本版实际 NumPy/BLAS profile 资格为空。`scope=actual-e6-numpy-blas`、FMA、FTZ、额外精度、未知归约和调用方自报的 `verified` 都不能获得实际证书。所有结果保留 `decision=null`，不授予质量、部署、补丁或回滚权限。输入记录的 SHA 只绑定传入字节，不认证它们来自真实执行。

## 文件

- `PROOF_AND_SCOPE.zh.md`：baseline 有向恒等式、保存 delta、RN64 有限递推、argmax 严格/弱门、零编辑与实际 BLAS 边界。
- `enclosure.py`：无文件/网络/模型依赖的检查器，另含只供合成资格的精确 RN 参考函数。
- `test_enclosure.py`、`FIXTURE_DESIGN.json`：12方法的预声明合成资格，预期不由待验源码回填；尚未执行。
- `SOURCE_IDENTITIES.json`：原函数、原冻结证明和五项 primary source 的来源；完整两份已有源副本在 `source_evidence.private/`。
- `PREPARATION_AST_ONLY.json`：本地 Python 身份和 AST-only 准备回执。
- `PROTOCOL_DESIGN.json`、`FREEZE.json`：当前源码和范围冻结；不包含执行授权。

真正剩余的接口缺口是实际后端的有效 refinement/误差合同及原始记录来源资格。一个 NumPy 版本字符串、CPU 信息或单点逐字吻合都不能独立补足它。本切片没有重新读取 checkpoint、TRAIN/TEST 或重复外部147实验，也没有把条件证明写成实际 E6 的质量结果。
