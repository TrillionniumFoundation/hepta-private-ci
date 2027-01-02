# 独立常控制参考自核 V1

这次运行只检查冻结参考 independent_reference.py（Git blob 51308117b799cd5f5491af6b4e99e4ed479f0116），没有调用或重跑候选 PDE 求解器。

## 实际结果

- 完成 3 个病例：有效朝边界漂移 d=0、d>0、d<0。
- 实际完成 12 次 100 位直接密度求积、12 个 killed 密度检查点。
- 33/33 个冻结比较通过，错误数 0。
- 最大绝对差 4.601920458620704355853245234190998900352262560118003741280448920743364055538459904386275688620728613e-81。
- 实际耗时 9.445340713005862 秒；mpmath 1.3.0。
- 这些是高精度数值差与启发式求积误差估计，不是严格区间误差包络。

PROTOCOL.json 在本次科学执行前落盘；SOURCE.json 在求积前写出源码身份。RESULT.json 保存每个实际输入、独立积分值、参考返回值、逐项误差和执行环境。程序未为通过而调整容差。

## 复现

在一个新的空目录放入下列三个原始输入，保持文件名：

| 文件 | Git blob |
| --- | --- |
| independent_reference.py | 51308117b799cd5f5491af6b4e99e4ed479f0116 |
| selfcheck_reference.py | 377ccd15a326e458c09264fd99d361b4c6211728 |
| PROTOCOL.json | fffe9ce67462f34bb61f412d6bd011c25ca31467 |

使用有 mpmath 的 Python 3 执行 `python3 selfcheck_reference.py`。程序核验参考源码 Git blob 后运行，并在同目录生成新的 SOURCE.json 与 RESULT.json。不要在保存本次原始 SOURCE/RESULT 的目录中重跑，以免覆盖运行证据；新输出的时间和环境应作为新的运行记录。

本次已执行原件：SOURCE.json Git blob 117cff6e1a120d379231f7fb6d24d09f435e8491；RESULT.json Git blob a8b008a7a90e5091ed2d1f17f696ab743c4dc33c。此说明是运行后形成的摘要，不冒充运行前协议。
