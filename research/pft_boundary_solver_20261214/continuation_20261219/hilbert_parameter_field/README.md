# 连续 Hilbert 参数场的有条件逆动作

本目录与现有总报告分离，包含完整证明、预注册解析协议、单次本地数值核验及来源冻结。

- DERIVATION_ZH.md：有限维观测的加权最小能量、无限输出 closed-range 边界、参数域 owner、白化局部收缩，以及两个必要性反例。
- PROTOCOL.json：固定 r、owner 切分、非线性系数、求积阶数、容差及最多 50 次 map 更新。
- check_hilbert_field.py：仅标准库和 NumPy，无 future import；直接公式与独立 Gauss–Legendre 函数积分对照。
- SOURCE_FREEZE.json：在运行前固定上述源码、协议和两份说明的原字节。
- RESULTS.json：执行后新建；只有所有已注册检查完成时 complete=true。

调用形式：

```sh
python3 -B check_hilbert_field.py \
  --source-freeze-sha256 FROZEN_MANIFEST_SHA256 \
  --output /absolute/new/path/RESULTS.json
```

输出文件必须不存在。执行器先核对外部给定的 manifest 摘要及全部冻结文件，再导入 NumPy、执行有限本地检查，并在写结果前重查来源。失败也保留明确 complete=false 的输出，不自动修改协议或重试。

线性问题中的唯一最小能量不等于历史参数可辨识；非线性求解只覆盖预先选择的有限维截面。解析证明给出全局有效 L 和本例的收缩条件，程序中的误差／posterior 数字仍是 F64 诊断，没有严格舍入包络。

这里的 owner 是同一进程内的可测参数域积分分块。没有执行真实主机训练、模型、校准或 final 数据，也没有通信或加速比结论。生成的计时只描述本地核验范围。

建议按两个可独立审阅阶段提交：先提交推导与说明，再提交协议／执行器／冻结与原始结果；不把生成的浮点记录误称为新的理论证明。
