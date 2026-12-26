# HCSN 自由边界研究、审计与本轮实现

日期：2026-12-13（America/New_York）。

**后续进展入口：** [2026-12-14 连续研究](../hcsn_free_boundary_20261214/README.md)补充了实际 CUDA 接触验收、完整回忆训练、负结果后的事件与数值修复、Taylor 条件性截断证明、边界消息图和混合训练合同。下文保留本次快照的历史状态；其中“CUDA 尚未执行”“原云释放 unknown”等文字应按后续回执读取，未回写原实验身份。

**研究判断：该结构可以形成可训练的连续边界神经算子；现有证据还不能支持普遍优于 Transformer/强泄漏模型的全模态大模型，或用直接权重编辑替代全部表示学习。** 本目录把已有成果、本轮实际实现/复算、条件性结论和未完成工作分开记录。

## 阅读入口

- [THEORY_AND_DECISION_ZH.md](THEORY_AND_DECISION_ZH.md)：金融模型如何映射、双贴合边界的非零风险梯度、持续发放条件、BP 与权重编辑的边界，以及 HIA 的职责。
- [MOVING_BOUNDARY_THEORY_ZH.md](MOVING_BOUNDARY_THEORY_ZH.md)：移动边界的生成元闭合、共同负荷下的有效定价参数、冻结边界反例及完整隐函数 Jacobian。
- [NOVELTY_AND_BASELINES_ZH.md](NOVELTY_AND_BASELINES_ZH.md)：金融／神经边界先例、期权激活、最新连续时间与事件梯度基线，以及分离通道形状和内生边界贡献的四格消融。
- [DIRECT_SOLVE_AND_TRAINING_ZH.md](DIRECT_SOLVE_AND_TRAINING_ZH.md)：可训练 contact 特征与精确 ridge 读出的变量投影集成；训练目标的包络梯度，以及外层目标不能省略的读出导数。
- [PARAMETER_GEOMETRY_ZH.md](PARAMETER_GEOMETRY_ZH.md)：货币／时间尺度的两条冗余方向、六个无量纲形状参数，以及如何避免归一化接收端消掉边界消息。
- [PRECISION_FEASIBILITY_ZH.md](PRECISION_FEASIBILITY_ZH.md)：单次 CPU FP32 私有副本诊断；算术预算通过，绝对资产编码丢失近界裕度的失败保留。
- [INTERVAL_PROOF_REPLAY_ZH.md](INTERVAL_PROOF_REPLAY_ZH.md)：实际重跑固定双稳态、跨零周期和连续相位传输的整数区间验证；明确其与新原生算子的范围关系。
- [REPO_AUDIT_ZH.md](REPO_AUDIT_ZH.md)：主线完整文件清单与远端分支盘点、关键实现、较新研究线、真实正负实验及复现缺口。
- [INTEGRATION_AUDIT_ZH.md](INTEGRATION_AUDIT_ZH.md)：沿 39 份关键文件追踪真实 Rust／Agentd／CI 调用链，区分已有可选集成与默认训练／预测闭环。
- [REPLAY_RECOVERY_ZH.md](REPLAY_RECOVERY_ZH.md)：R19 三个历史入口的精确依赖与档案恢复；默认只读、隔离写入，保留原失败结果与编译器阻塞。
- [LATEST_RECHECK_ZH.md](LATEST_RECHECK_ZH.md)：本轮真正重新数值计算与仅复核历史日志的区分。
- [RUNTIME_AND_HIA_ZH.md](RUNTIME_AND_HIA_ZH.md)：实际 Colab/Kaggle readiness、云任务状态，以及 live HIA profile 的能力范围。

## 固定来源与覆盖范围

主线基准为 `e76b324a27d8fdb4a3aeddbf2794123c860c48d5`；本轮重点复算的 Dec12 研究来源为 `1936e7e39c4f7ad82e2cb064086b5a04b290747d`。另追踪 Dec07–Dec09 多条研究线，详见审计和 `audit_scope.json`。

初始盘点完整枚举 12,548 条主线路径及 5,795 个远端 heads，并深读、保存和核对 45 个主线关键文件与 18 个研究分支文件。它不是对每条分支和每行源码的完整语义审查，也没有把所有历史实验重训。后续的实际源码复算、代码 review 和数值实现扩大了相关模块的检查范围；没有把路径数当作逐行审计数。

## 本轮已经完成的工程推进

| 对象 | 本轮修改或执行 | 直接证据 |
|---|---|---|
| 主线 R22 | 稳定权益双零点；同一物理参数盒接纳 `x∈[0,.6]`，风险在零点保留继续区一侧导数 | `native_boundary_verification.json`：1,573 值行、2,200 Jacobian 项；520 个旧域输入逐值/导数一致 |
| R22 autograd | CPU FP64 一阶桥；固定 V 的边界链式项；严格 dtype；拒绝不完整二阶图 | `native_autograd_verification.json`：11 项通过；原生 self-teacher 集成拟合通过 |
| 新双贴合 native | 联立恢复额与 B，alpha 内生；四输出、九方向 AD；支持负 margin 与跨零 C1 | `contact_native_verification.json`：1,035 值行、256 角点、828 Jacobian 项 |
| 双贴合版本交叉 | 对固定 Dec12 的现有闭式实现独立比较 | `contact_closed_form_crosscheck.json`：32 行同点交叉及状态导数 |
| 双贴合 autograd | 跨零真实一阶 BP；固定 V 链式；全部样本从 x=0 初始化 | `contact_autograd_verification.json`：10 项通过，损失 .0210920 → 7.1946e-10，33/31 个负/正状态 |
| 双贴合纯张量实现 | 同一局部参数域；共享物理参数与资产广播；真实 tensor autograd | `contact_tensor_verification.json`：CPU FP64 的 12 项检查通过，776 值行、27,936 Jacobian 项；CUDA 未执行 |
| 动态特征与直接读出 | 每步重解 ridge，真实更新 11 个上游参数；独立 sin/poly 标签 | `variable_projection_v2_receipt.json`：10 项通过；训练 envelope 梯度与独立 QR 差分一致；外层 detach 的漏项反例保留 |
| 最新显式 flow | 重算 30,001 个插值点、逆映射、50 组输入/权重方向导数 | `latest_recheck_receipt.json`；HX BPTT 方向误差最大约 4.61e-11 |
| 最新反馈反例 | 重新计算多个根、二周期与受限修复条件 | 同一复算 receipt；保持光滑不等于全局唯一性的反例 |
| 边界几何 | 重新计算跨零斜率、局部状态信息与显式 flow 平衡点线性化 | `boundary_geometry_receipt.json` |
| 参数尺度与通信 | 从定价方程推导两条尺度对称；固定 x 与固定 V 分开验收 | `parameter_geometry_receipt.json`：10 项通过；解析秩上界为 6，采样 SVD 未被当作满秩证明 |
| 固定周期区间证明 | 新编译、执行原 GMP 验证器，复算全部 17 行证书 | `interval_proof_replay_receipt.json`：逐字节匹配原输出，来源未改；固定外环落入新核 margin 域，未转移为浮点流证书 |
| FP32 精度诊断 | 90 个直接状态、3,240 个导数项及 6 个固定资产输入；生产核未改 | `fp32_feasibility_receipt.json`：算术预算通过，资产编码分辨率 FAIL；不能视为 CUDA 或生产 FP32 验收 |
| 历史复现准备 | 恢复 18 个固定依赖与 175 个逻辑档案；核对 7 个冻结/发布绑定 | `replay_recovery_receipt.json`：16 项准备检查通过；原科学实验未重跑，历史 native 编译器路径仍阻塞 |

新双贴合原生算子位于 [native_contact_20261213](../../tools/hcsn/native_contact_20261213/README.md)，局部状态域是 `[-.1,.3]`，八个物理参数采用小盒和逐输入充分条件检查。它包含本轮重新验证的固定外环 `x∈[-.094561462993381,.174025510187554]`，但没有覆盖最新 flow 表的全部 `[-8,8]`。固定精确流的周期证书不自动成为浮点积分器、训练后参数或整个网络的持续发放证书；跨实现身份见 `interval_proof_comparison_identity.json`。

原生求值用 16 点 Gauss–Legendre 求积；65 位 closed resolvent、权益 Green 积分、逐期限债务积分和现有 SciPy 闭式实现提供不同表示的核验。它们检验同一个数学合同，不是四套相互独立的经济模型。角点和采样测试不构成全域统一误差证明。

R22 原生桥与新双贴合桥都限定 CPU float64、一阶 autograd。子进程传输是资格验证接口，未声明训练吞吐优势。所有 self-teacher 拟合都只检验梯度能传到上游参数，不是独立任务泛化。

新增 `tensor_kernel.py` 消除了定价路径中的子进程调用，保持内生 B/alpha 与物理参数的真实张量求导。已执行的 CPU FP64 对照最大值差为 2.14e-14、scaled Jacobian 差为 1.23e-14；交叉广播梯度差为 3.51e-15。它接受 CUDA FP64 张量，但尚无 CUDA 验收，数据依赖检查会同步设备状态。没有据此宣称 GPU 提速、FP32 合格或边界二阶可微。

随后在只改变 dtype gate 的私有内存副本上执行了一次 CPU FP32 诊断，未改生产文件或原守护合同。其同输入前向／一阶导数在预定预算内，但 `B≈57.8` 时通过绝对资产 V 编码的 `x=1e-8` 被舍入为零；另有固定资产样本发生边界侧别翻转。整体失败回执保留，原 API 仍拒绝 FP32。直接传 log-margin 是候选协议；若语义保持固定 V，仍需保留边界链式梯度及完整误差预算。

## 本地复现

依赖：Linux libm、支持 edition 2024 的 Rust、Python 3、mpmath；桥验收另需 PyTorch。实际原生验收编译器为 Rust 1.95.0，桥环境为 PyTorch 2.13.0+cpu。以实际回执中的环境为准。

```sh
rustc --edition=2024 -O tools/hcsn/native_value_channels_r22_20261102/main.rs -o /tmp/hcsn-values
python -B tools/hcsn/native_value_channels_r22_20261102/verify_near_boundary.py --binary /tmp/hcsn-values --box-grid --output /tmp/hcsn-values-check.json
python -B tools/hcsn/native_value_channels_r22_20261102/verify_torch_bridge.py --binary /tmp/hcsn-values --output /tmp/hcsn-values-autograd.json
rustc --edition=2024 -O tools/hcsn/native_contact_20261213/main.rs -o /tmp/hcsn-contact
python -B tools/hcsn/native_contact_20261213/verify.py --binary /tmp/hcsn-contact --output /tmp/hcsn-contact-check.json
python -B tools/hcsn/native_contact_20261213/verify_torch_bridge.py --binary /tmp/hcsn-contact --output /tmp/hcsn-contact-autograd.json
python -B tools/hcsn/native_contact_20261213/verify_tensor.py --binary /tmp/hcsn-contact --output /tmp/hcsn-contact-tensor.json
```

`--prior-binary` 可额外检查 R22 旧域逐项一致，需先在固定旧源码构建对应执行文件。原始验收回执保留实际执行身份；仓库 `just fmt` 只拆分 import 和调整换行，`contact_format_identity.json` 保存新双贴合核的准确格式化前后 hash 与机械差异，没有把原结果悄悄改绑到另一个 binary。

## 云端诊断的界限

实际 Colab **Tesla T4 smoke 已执行并通过**，包括 FP32/FP64 矩阵梯度与 257 点 CDF 导数。后续 contact 输入已完整传输并校验 SHA，但科研 job 在 dispatch 前遇到 `AUTH_KEYRING_LOCKED`，`submit_attempts=0`，现已本地取消；contact CUDA 验收尚未运行。原 owned runtime 的官方 collect 已收回 smoke，释放仍为 `unknown`，不能标记为已释放。[COLAB_RECOVERY_ZH.md](COLAB_RECOVERY_ZH.md) 保留解锁后协调同一原请求的路径。

`colab_gpu_smoke.py` 用于实际 CUDA 设备、矩阵与 CDF 导数检查。`make_cloud_reference.py` 从固定 Dec12 源码生成 3,465 个新位置和 C1 Hermite 表；`cloud_contact_check.py` 明确要求 CUDA，检查 FP32/FP64 前向和一阶梯度、GPU gradcheck 与一个四参数合成拟合。没有 CUDA 会明确失败。

该表固定了金融物理参数，验证的是 K/R 及状态导数；它不证明八个物理参数在 GPU 上训练，也不验证隐式递归模型或大任务收益。其数据生成有 CPU preflight；**只有实际 CUDA 任务和收回的验真产物才能计为云端实验成功**。执行状态与资源释放以运行时报告和原请求回执为准。

发布前只删除了两个 cloud helper 的文件尾多余空行；`cloud_format_identity.json` 记录原始与发布源码 SHA、准确差异和 Python AST 一致性。上传回执继续绑定实际上传时的原字节，没有改绑科研结果。

## 仍需保留的研究问题

1. 新局部算子到完整振荡轨道、模型版本、默认系统路径和更大参数域的统一。
2. 新数据、强泄漏/SSM/现代注意力基线、同质量首达时间和完整成本计量。
3. 原始全模态表示学习、大模型规模曲线和独占设备能耗。
4. 权重编辑的可行子空间、重编码与保持质量；所测直接编辑方案无条件同质量/更快替代全部训练的主张已有反例。这不表示 BP 是唯一可能的学习算法。
5. HIA 数值库、批量执行与后端支持；整数转换/比较核不等于现成浮点训练后端。
6. 当前云请求的可追踪完成/失败和资源释放，以及真实主动研究时长。没有安排定时续研或人为拉长实验来充当 20 小时研究。

最新研究分支原有的 54 项登记是其历史状态：32 项限定通过、16 项部分、3 项反例与条件解、3 项开放。本轮局部工程验收不把全部历史登记改为通过，不把“能够训练”与“已经显示独有优势”合并为一个结论。

本轮仍未完成用户要求的 20 小时主动连续研究，也未完成所有文件/分支的逐行语义审查或所有科研目标。新的准备检查、数值验收、固定证明复算、反例和云端阻塞分别保留其状态；没有用定时任务、排队或长时间等待替代主动研究时长。
