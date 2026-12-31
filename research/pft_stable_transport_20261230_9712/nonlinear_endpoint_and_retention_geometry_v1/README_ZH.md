# 非线性端点控制与严格保持几何

本目录保留两项完成的推导、独立审阅和根补正。`rkhs/` 是固定已知 RKHS、有限点状态与给定度量下的非线性端点控制；`rkhs_peer/` 是全文独立数学审阅；`retention_geometry/` 给出目标编辑必然影响邻域及 raw-logit 与 KL 保持标准的差别。主稿与根补充须一并阅读。

## 已完成的结论

1. 给定完整路径时，场提升必须同时满足逐时范围条件与有限能量积分。最小 Hilbert 场唯一；奇异系数、任意可行场与历史权重未必唯一。未知路径仍需求解路径优化。
2. 在全域共同增长/Lipschitz 条件且已有有限能量硬可行控制时，弱紧性与轨迹一致收敛给出最小值存在。圆上的旋转例子严格构造两个不同的全局最优解，否定端点加最小能量普遍识别唯一历史权重的推断。
3. 非线性 Hamiltonian 与随机 FBSDE 为所述条件下的必要系统。正常乘子须有正规性；异常分支不能删除。随机合同补齐渐进可测、联合 Borel 与积分版本；保留状态依赖 diffusion 的导数项和终端负号。
4. Cell 正交直和共享一个 costate。一般物理 SPD 代价必须保留全部交叉块，白化可分性不等于物理多机独立或通信免费。
5. 给定整条路径能否由共享静态参数实现，取决于明确的最小二乘残差是否精确为零。这与仅要求相同端点是不同问题。
6. 固定 head 编辑下，目标增量、严格保护容差与参数范数共同产生必然失败的开邻域。任意小 KL 和 argmax 保持可以与 raw-logit 门失败同时发生；二 token 例子给出完整证明。

## 审阅补正与证据范围

Root 全文阅读两项主稿及独立 RKHS 报告，接纳其公式；补充文件明确随机过程可测合同、确定性软终端可微性与 R2 正式出版身份。原作者版本和独立审阅都保留原 SHA，不以改写历史文件隐藏补正。

本次没有运行模型、数组、优化器、FBSDE、HIA 或云实验。没有重新解释新32为留出数据，没有更改原严格 raw 阈值1/5000。邻域质量、真实 native 统一误差、未知共享 Transformer body 参数、真实多运营商效率仍需要各自证据。

## 文件定位

- `rkhs/FIXED_RKHS_NONLINEAR_ENDPOINT_CONTROL_V1_ZH.md`：完整定理、反例与推导。
- `rkhs_peer/INDEPENDENT_RKHS_ENDPOINT_REVIEW_V1_ZH.md`：逐项证明核对及阅读范围。
- `ROOT_MEASURABILITY_AND_PUBLICATION_SUPPLEMENT_V1_ZH.md`：必须与主稿合读的补正。
- `retention_geometry/TARGET_NEIGHBORHOOD_AND_RAW_KL_MISMATCH_V1_ZH.md`：保护几何、KL界与native误差条件。

既有实际新32结果见提交 a595a8cf93ef0ee04e141a52bad09b6bea21b979；本目录只说明与其相关的数学边界，不声称已经量化这些失败的几何原因。
