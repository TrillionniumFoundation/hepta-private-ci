# main 65034801：确定性单事件与 Phase4 事件桥接独立审阅

## 结论与审阅范围

固定 `TrillionniumFoundation/hepta-private-ci@65034801a8272cc693b9fe8046a85ed397252dda`。本审阅覆盖 `research/pft_stable_transport_20261230_9712/` 下本次导入的全部 49 件、344,593 B：44 份去重非空文本全文阅读，三个与已读文本逐字相同的副本、两个空 stderr 另核字节。没有只枚举而未读内容的非空材料；重复副本不能算成额外方法或运行。完整逐文件 Git blob、SHA256、字节数与阅读分类见 `READ_SCOPE.json`；其中副本的全文内容由逐字相同的已读原件覆盖。这是对根任务已获取的固定版本原件的独立内容审阅；没有重新枚举全仓，没有导入被审模块，没有求解、参考器、模型、原生或训练运行，没有修改主干或任何 ref。

**在所声明的固定确定性单事件范围内，没有发现必须先更正的数学符号、参数映射或实际记录对应错误。这项进展建立了跨事件的梯度接口及一个真实 Phase4 数值实例，尚未建立直接权重最优编辑，更没有证明全面取代 BP。** 原作者已完成的数值运行应计入已有研发进度，不能被本审阅的“0 新运行”误写为全部仍未执行；同样不能将已有有限验证提升为实际训练、原生系统或生产资格。[原数学接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65034801a8272cc693b9fe8046a85ed397252dda/research/pft_stable_transport_20261230_9712/hcsn_single_event_v1/MATHEMATICAL_INTERFACE_V1_ZH.md)；[桥接理论与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65034801a8272cc693b9fe8046a85ed397252dda/research/pft_stable_transport_20261230_9712/hcsn_phase_event_bridge_v1/THEORY_SCOPE_V1_ZH.md)。

## 已闭合的具体数学与源码接口

### 1. 事件时刻、重置与损失需要一起求导

源码允许前后状态维数不同的矩形重置，不要求重置可逆。对横截事件，令

\[
\gamma=g_t+n^T f^-\ne0,\quad A=R_q,\quad
v=f^+-Af^--R_t,\quad
b=L^--L^++\ell_t+\ell_q^T f^- .
\]

实际实现的盐跃矩阵、参数跳变和反向接口为

\[
S=A+vn^T/\gamma,\qquad B_\theta=R_\theta+vg_\theta^T/\gamma,
\]
\[
\lambda^-=S^T\lambda^++\ell_q-(b/\gamma)n,
\quad \mu=(b-\lambda^{+T}v)/\gamma,
\quad G_{\rm event}=\ell_\theta+R_\theta^T\lambda^+-\mu g_\theta.
\]

这里 `lambda = -p` 的符号与源码采用的 Hamiltonian 约定一致；运行成本、junction cost、显式时间依赖及参数化 guard 都有对应项。没有把事件前状态敏感度再错误地重复乘进事件参数项。`gamma=0`、不在 guard 上、区段端点等情况拒绝，而不是以一个小正数替代分母。这正是“固定事件拓扑内如何给参数分配全局信用”的接口，不能删掉事件时刻导数后只对 reset 求导。[完整实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65034801a8272cc693b9fe8046a85ed397252dda/research/pft_stable_transport_20261230_9712/hcsn_single_event_v1/event_pullback.py)。

`Fraction` 的精确性针对传入的有限 jet 数值。如果 jet 来自浮点 ODE，精确化的是这些浮点数的精确有理值，不能据此认证连续轨迹或原始实数梯度。

### 2. 原 Phase4 参数含义得到明确衔接

桥接保留原四维状态 `(z0,a0,z1,a1)`；从原 16 列参数导数中只选取 `[0,1,2,3,4,5,7,8,9,10,11,12,13,15]` 这 14 个既有 feature 坐标，再附加阈值 `h`、reset 值 `r`。新旧导数矩阵恰好都宽 16，不代表参数语义相同；本源码按固定来源只转换一次，并明确列顺序。[映射实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65034801a8272cc693b9fe8046a85ed397252dda/research/pft_stable_transport_20261230_9712/hcsn_single_event_v1/phase_event_geometry.py)；[桥接实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65034801a8272cc693b9fe8046a85ed397252dda/research/pft_stable_transport_20261230_9712/hcsn_phase_event_bridge_v1/phase_bridge.py)。

事件前以单调 `z0` 作积分自变量，状态含物理时间；guard 精确等于 `z0=h` 来自这个坐标终点，源码没有偷偷将近似时间根投影到 guard。其余状态和事件时间仍有数值误差。前向敏感度明确是固定物理时间的敏感度，除以 `f0` 后沿该坐标推进；随后使用 `tau_theta=-(Sminus[0]+g_theta)/fminus[0]` 与 `Splus=S*Sminus+Btheta`。这避免混淆固定物理时间与固定 hodograph 坐标的导数。

固定算例为初态 `(0,-16,0,0)`、外部输入 0、终点 `T=1/8`、基准 `h=1/8,r=-4`。理论给出的前后区段包络能够支持该局部实例的横截与单事件拓扑，但仍依赖原金融算子在所声明光滑域内的条件：例如 `log(V/b)>0.01`，而不是 `V>b+0.01`。采样到的正 margin 不是整个连续轨迹的区间证明。不能借此覆盖 grazing、Zeno、同时多事件、Brownian 首达导数或任意初态/时域。

## 已有实际执行：逐原件读回后的准确结果

下表全部来自原作者已封存记录。本轮只验证字节、计数、源绑定及论断对应，没有重新计算科学结果。

| 原执行层 | 原件中的实际结果 | 可以支持的结论 |
|---|---|---|
| 单事件有理控制 | 18 组，174/174 检查；20 次 API 尝试，12 返回、8 预期拒绝；1000 次显式有理算术计数 | 给定 jets 的有限代数与拒绝控制一致；没有 flow、ODE、root locator 或模型调用 |
| Phase4 确定性桥接 | 7 条 hybrid 运行，16 次 DOP853 积分，3384 次 flow 均返回并通过检查，5 次 exact API | 基准实例前向/反向接口与三个冻结有限差分方向相符 |
| 子进程原终态 | `wait4` raw status 0、return code 0，stdout 37,519 B、stderr 0，两个管道均 EOF | 原科学子进程确实完成，非仅 source-only 或 UNKNOWN |

单事件 `RESULT.json` 的 SHA256 为 `778f38580562f4948c400963e2fcd1cb886f418bdc53b3e7432a58c21f16b3f8`；原执行源提交 `3ce8b98630bd1aa140cb3007de392da6e2b11f76`、launch 提交 `6430f9b8773d81e0d000d5ffa3c2eb1b94fa955a`。其 bash `time -p` 为 real 0.16 s、user 0.12 s、sys 0.02 s，精度 0.01 s；tool wall 为 0.154717581 s，RSS 未测。它们是不同计时范围，不能相加。[完整单事件结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65034801a8272cc693b9fe8046a85ed397252dda/research/pft_stable_transport_20261230_9712/hcsn_single_event_v1/actual_result_v1/RESULT.json)；[原验收与成本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65034801a8272cc693b9fe8046a85ed397252dda/research/pft_stable_transport_20261230_9712/hcsn_single_event_v1/actual_result_v1/ROOT_ACCEPTANCE.json)。

Phase4 基准事件时间为 `0.00781319227250074`，目标值 `129.07987749966782`；16 维前向/反向梯度最大绝对差 `8.193445921733655e-13`。冻结差分步长 `2^-14`，三个方向的绝对差分别为：

| 方向 | 已保存的绝对差 |
|---|---:|
| 14 个原物理参数的一个组合方向 | `1.837096481882572e-10` |
| 阈值 h | `2.4169977130839015e-10` |
| reset r | `1.0627516644490242e-9` |

这是三个方向的有限差分检查，不是 16 个坐标逐一独立验证。前向与反向路径共同使用原 `Fq/Fp`，一致性也不能单独排除两者共享的原始导数缺陷。数值 guard 残差为零的解释应保留前述 hodograph 语义，不能写成时间根误差零。[完整科学 stdout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65034801a8272cc693b9fe8046a85ed397252dda/research/pft_stable_transport_20261230_9712/hcsn_phase_event_local_once_v1/actual_local_v1/child.stdout)。

完整科学子进程成本是 wall `22.755090673999803 s`，user `18.737284 s`、sys `1.191798 s`，合计 CPU `19.929082 s`，peak RSS `58,724 KiB`。内部自报 wall/CPU 在最终序列化前截止，不能替代这个全子进程量。外层自己的最终完整生命周期成本仍为 `null`；`actual_observation_v1/TERMINAL_STDOUT.json` 与 `TERMINAL.json` 逐字相同，是同一回执的副本，不能补成另一个独立 service 终态证明。[完整原终态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65034801a8272cc693b9fe8046a85ed397252dda/research/pft_stable_transport_20261230_9712/hcsn_phase_event_local_once_v1/actual_local_v1/TERMINAL.json)。

旧 `prepared_not_executed`、断连和冻结文件刻意保留其历史状态；当前实际结果应由 `actual_result_v1/`、`actual_local_v1/` 判断，不能择一覆盖另一阶段。原集成文档正确说明这些范围。[集成说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65034801a8272cc693b9fe8046a85ed397252dda/research/pft_stable_transport_20261230_9712/hcsn_phase_event_bridge_v1/INTEGRATION_REVIEW_20270101_ZH.md)。

## 对“结构编辑取代 BP”的实际意义和剩余距离

本次可确认的进展，是为带 reset 的神经算子补上事件前后共同目标的导数连接，防止忽略时钟变化导致错误的权重更新方向。原 `kernel.py` 的 `Dual` 提供前向自动微分，桥接又显式求前向敏感度及反向 costate；这仍是梯度/信用分配方法。它可作为结构化优化器的准确接口，允许将来比较直接局部解、伴随法和时间展开实现的成本，但本次没有这种比较，也没有执行优化迭代。[原算子内核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65034801a8272cc693b9fe8046a85ed397252dda/research/pft_stable_transport_20261230_9712/hcsn_phase_event_bridge_v1/vendor/tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py)。

从此结果到可审核的在线权重编辑，还缺少以下具体连接：

1. **编辑结果本身。** 目前产物是梯度，没有求出的权重修改、优化前后同一目标、保护集或实际编码后目标检查。某些固定线性/低秩子问题可以直接求最优，但本非线性事件系统未由这些导数自动获得全局闭式最优。
2. **编辑后的拓扑与域检查。** 必须重新确认参数更新未跨出光滑域、没有新增或消失事件、没有接近 `gamma=0`；固定算例的裕量不自动覆盖任意更新。即使局部一阶方向正确，有限步仍需要余项或独立准入控制。
3. **数值与成本比较。** 未提供统一 ODE/浮点误差界、16 坐标独立参考或同精度同目标的 BP 成本基线。当前 7 条轨迹及 16 次积分是验证成本，不能当作训练吞吐优势。
4. **真实使用与多 Cell。** 49 件中没有授权用户/agent/MCP 轨迹训练、跨 Cell 路由/异步执行、候选采用/撤销、留出收益或 PoUW 结算接线；没有 HIA/native 执行，也没有 foundation-model 能力结果。不能从单事件接口推出“更多用户必然产生更强全局模型”。

工程上另有一个容易误判的重现条件：原 science root 必须恰好是 13 个冻结文件加 `SOURCE_FREEZE_V1.json`。归档目录后来加入 peer/integration 文档；把整个当前归档目录直接交给原 exact-roster loader 会被拒绝。应按冻结清单物化单独运行目录，而不是放松来源守卫。记录的 Python 3.13.5、NumPy 2.2.4、SciPy 1.15.3 及部分发行元数据也不等于全依赖/BLAS 字节封存。[来源装载器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/65034801a8272cc693b9fe8046a85ed397252dda/research/pft_stable_transport_20261230_9712/hcsn_phase_event_bridge_v1/source_lock.py)。本轮未执行任何重现尝试。

## 全文阅读清单与仅保全范围

下列文件均在固定前缀 `research/pft_stable_transport_20261230_9712/` 下。全部非空文本已完整阅读；`READ_SCOPE.json` 为逐件完整路径/字节身份清单，不把目录枚举算成代码审查。

**`hcsn_single_event_v1/`，21 件：**

- `README_ZH.md`、`MATHEMATICAL_INTERFACE_V1_ZH.md`、`LITERAL_CONTROL_PROTOCOL_V1_ZH.md`、`event_pullback.py`、`phase_event_geometry.py`、`check_literal_controls.py`。
- `AUTHORING_STATUS_V1.json`、`EXECUTION_PREPARED_V1.json`、`LOCAL_LAUNCH_BINDING_V1.json`、`SOURCE_BINDINGS_V1.json`、`SOURCE_FREEZE_V1.json`、`INTEGRATION_PROVENANCE_20270101.json`、`INTEGRATION_REVIEW_20270101_ZH.md`。
- `peer/REVIEW_SOURCE_IDENTITIES_V1.json`、`peer/SINGLE_EVENT_JUMP_GRADIENT_INDEPENDENT_PEER_V1_ZH.md`。
- `actual_result_v1/README_ZH.md`、`ROOT_ACCEPTANCE.json`、`INTENT.json`、`PROCESS_TERMINAL.json`、`RESULT.json`；同目录 `stderr.log` 为空，按零字节保全。

**`hcsn_phase_event_bridge_v1/`，19 件：**

- `THEORY_SCOPE_V1_ZH.md`、`PROTOCOL_V1.json`、`SOURCE_FREEZE_V1.json`、`ROOT_SOURCE_REVIEW_V1.json`、`phase_bridge.py`、`run_fixed_probe.py`、`source_lock.py`、`INTEGRATION_PROVENANCE_20270101.json`、`INTEGRATION_REVIEW_20270101_ZH.md`。
- `independent_peer/INDEPENDENT_PHASE_EVENT_PEER_V1_ZH.md`、`independent_peer/READ_IDENTITIES_V1.json`。
- `vendor/single_event/event_pullback.py`、`vendor/single_event/phase_event_geometry.py`：全文语义已读，并与上列原件逐字等价。
- `vendor/tools/hcsn/phase_network_20261230/model.py`、同目录 `feature_chart.py`、`parameter_gauge_20261230/gauge.py`、`feature_gauge_20261230/gauge.py`、`parameter_flow_20261230/model.py`、`calibrated_operator_r11_20261031/numerics/kernel.py`。

**`hcsn_phase_event_local_once_v1/`，9 件：**

- `README_V1_ZH.md`、`PROTOCOL_V1.json`、`SOURCE_FREEZE_V1.json`、`run_once.py`。
- `actual_local_v1/INTENT.json`、`actual_local_v1/TERMINAL.json`、`actual_local_v1/child.stdout`；同目录 `child.stderr` 为空，按零字节保全。
- `actual_observation_v1/TERMINAL_STDOUT.json`：全文及与前述 terminal 的逐字相等关系已核。

**本轮没有全文重新审阅的外部范围：** `SOURCE_BINDINGS` 引用的完整 24 源旧接口审计、未导入这 49 件的 `phase_adjoint_20261230_r2/model.py`、链接的旧 reset/background 全文、完整安装的 SciPy/NumPy/BLAS 及历史 service supervisor。它们只作为已保存来源引用保留，不借原作者或前任 peer 的阅读声明算成本轮独立全文审查。

附带的 `audit_saved_metadata.py` 只读保存的 bytes/JSON，不导入被审代码。一次执行结果为 224 项身份/计数一致性检查通过、0 失败；这 224 项不是新科学检查，也不能加入原 174 项或其他实验通过数。
