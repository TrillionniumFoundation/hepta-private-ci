# PFT 实标量输入边界修复

## 固定来源与实际缺口

基底是 `cfd765bee95f5beff7a4985ab5b9d11f890d0e39`，不是随后继续变化的 main。原包 17 个文件的完整字节与 Git blob 已核。独立分支为 `fix/pft-real-scalars-20261230-b949`。

在原源上只执行一次有限接口诊断：8 个入口 × 12 种输入，共 96 次调用，Python 3.12.16 / NumPy 2.3.5，exit 0、0.7075575300004857 秒。没有模型、训练、前向或分解拟合；需要分解的有效参数路径由明确的测试异常阻断。原 stdout 为 25,099 B，SHA256 `398de1636d88f7e7997fbf4c540b5a1277ffbaf2f87dfcb2664ba0670a641fd3`。

`np.complex128(.5+2j)` 通过了 margin/transport 的正数门、observable 的非负门、Summary residual、recover rcond、drift epsilon、completion protected drift，以及实际 metric no-op 的 ridge 入口。转换发出 ComplexWarning 并丢弃虚部；其中 recover 和 epsilon 仅确认通过标量门，之后的分解/范数入口被诊断阻断，不能称完整求解通过。零维布尔数组也绕过了原布尔类型检查；它是否最终通过仍取决于正数或 [0,1) 等原数值范围。

普通 Python bool、NumPy bool 标量和 NaN/正负无穷原本已拒绝，本修复不把这些旧行为误列成新发现。Python 原生 complex 原本也被 float 拒绝；实测缺口包含 NumPy complex 标量。

## 最小改动

新增共享 `scalar_inputs.py`，先检查实数类型与维数，再转换为普通 binary64 float，并检查有限性。正数和非负数规则复用同一入口。margin、mergeable Summary/rcond、transport ridge/epsilon、observable tolerances/rcond 和 completion drift 接入该入口。`metric_margin_readout.py` 通过原 margin 导入自动使用修复，不改其源码、目标、QR/SVD/缩放算法、预算或舍入门。

保留 Python/NumPy 有限实数、Fraction、Decimal 和零维实数数组；保持显式允许的 None（默认 rcond 或未指定预算）。拒绝所有复数（包括零虚部）、布尔及零维布尔数组、非标量数组、字符串、对象数组和只实现 __float__ 的非数值对象。后几项是明确收紧的类型合同，不冒充本次原 96 调用已逐项实测。拒绝发生在信息丢失转换之前，不靠屏蔽 ComplexWarning。

有效实数仍使用原 float 转换的 binary64 舍入；本改动不提供精确实数表示或向外舍入证明。`linear_feasibility.py` 的既有 binary64 数组/有理数乘子检查未发现同类直接转换缺口，保持原字节。本修复也不声称覆盖所有数组接口或完成 PFT 全库审计。

## 有限资格范围

新增 8 个测试函数，涵盖正实数兼容、非实数与非有限值无 warning 拒绝、Summary 各真实消费者、metric/completion 的 no-op 公共入口、rcond/epsilon/ridge/observable 门在分解前拒绝，以及既有 standalone 导入方式。测试使用固定极小矩阵；QR/SVD/lstsq 等拟合入口设为明确拦截器，不执行拟合或科学面板。

本提交冻结时测试尚未执行。测试原件和实际终态将另行保留；不以 AST 解析或源码审核计作通过。原 `just fmt --base cfd765bee95f5beff7a4985ab5b9d11f890d0e39` 在测试结束后执行，之后不重跑测试。该目录不属于原 formatter 的 Python owner 范围，若实际输出 no changed files need formatting，只按这一结果记录，不宣称 Ruff 格式化。
