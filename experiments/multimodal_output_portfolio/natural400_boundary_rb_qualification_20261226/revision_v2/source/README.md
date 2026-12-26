# natural400 边界 Rao–Blackwell：有限评分与 Gaussian 资格候选

本目录是独立的 v2 保全修订候选；v1 首失败及其已付数值永久保留。原七文件理论/评分器已发布于
`b255f148986fb7f6eb6d4b26dc18ac5780b60d29`；这里的
`boundary_counterfactual.py` 与原评分器逐字相同。

固定范围为 18 项整数评分/拒绝语义和 3 组 Gaussian 条件导数，共 21 项。
Gaussian 部分比较边界跳量和与独立 CDF 分区期望的 12 个中心差分；
不是对固定噪声下的 argmax/round 硬分数作差分。

- `gaussian_boundary.py`：最小可调用 density、目标联合律下的 quality/moment 表、
  完整已提供阈值求和和两个背景的 antithetic 平均。
- `cdf_reference.py`：独立 erfc 分区期望，不调用边界导数公式。
- `exact_reference.py`：完整整数 SSE 重算与三字节全部对齐路径。
- `qualify_cases.py` / `rb_fixtures.py`：完整固定矩阵和计数。
- `run_qualification.py` / `qualified_io.py`：准入、原件保全和权威终态。
- 同级 `execution/execute_once.py`：一次进程、失败前缀、完整源码快照和归档监督器。

本候选尚未运行；所有 PASS/误差/计数均待首次执行观察。
已做的 AST/compile-only 不导入候选、不求任何分数或 Gaussian 数值。
源码发布并经 root 明确授权后，才允许使用 execution/PLAN.json 的唯一首次命令。

这不是原 IEEE 整图的严格误差包络，也不是 finite-MC 非线性根目标的无偏梯度资格。
没有模型、RNG、媒体 payload composition/解码、训练或硬接受；UTF-8 输入准入解码单独计数。
完整 PCM 65534×8000 阈值矩阵不在本轮范围。

本次只修记录器、明确阶段durability，并插入非科学协作探针。完整说明见 RETENTION_REVISION_ZH.md；旧失败身份及root读回范围见 FIRST_FAILURE_PROVENANCE.json。先独立role io六项，再由root核完整实际原件另授权role qualify；不自动连跑，原21矩阵及资源不变。当前两个角色均0执行。
