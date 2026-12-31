# 并发 HCSN 二阶扫描增量审计

审阅日期：2026-12-28（America/New_York）。仓库：`TrillionniumFoundation/hepta-private-ci`。固定提交：`d58520d330c6fe5e2c3a0eb58db904da898f3b6e`。比较基点：`37419ad1ec192c5392c42098ad6df5a19fcd10bd`。

## 1. 结论与覆盖范围

这次增量实现了一个**明确选择的、支持二阶自动微分的 HCSN stem 执行方式**：`RenewalSecondOrder` 为已有三角仿射工作量线性扫描提供可微反向传播，`SecondOrderStem` 将其接入完整 stem 的 block 构造。它保留现有参数布局，并设计了与普通顺序计算及数值二阶导数的比较测试。这是可复用的实现增量。

当前 joint-clock、多步抽样反馈和一般 NDU 敏感度资格程序均未导入这个新执行方式。尤其 joint-clock 的系数依赖共同前态和剩余预算，不能直接用“全序列系数已经给定”的扫描复杂度代替整个反馈模型的复杂度。该提交也不改变一般 NDU 的 driver、BSDE 求解、原始输入聚合或自然输出 decoder。

本附录通过 GitHub connector 在上述精确提交逐一读取全部四个新增文件；还完整读取了既有 `scan.py`，读取父类 `HCSNStem` 的构造与 forward 相关片段，并检查本轮相关模型的导入入口。四份原始文件的字节散列及 Git blob 身份均已复核。**本次增量审计没有运行这些测试，没有运行吞吐量基准，没有修改对方源码。** 以下区分静态实现、测试设计和执行证据。

运行代理另已核验比较基点是目标提交祖先、增量只有这四个新增文件，并核验相关既有依赖的 blob 身份；本附录不重复该 Git 门，也不把身份检查算作二阶数学或数值测试。

## 2. 精确源码身份

以下文件均位于 `tools/hcsn/linear_work_scan_20261228/`，链接固定到本次审阅提交。行数按原始 UTF-8 内容计，字节数包含末尾换行；Git blob 与内容 SHA-256 是不同身份字段。

| 文件 | 字节数 | 行数 | 本次完整阅读 |
|---|---:|---:|---|
| [SECOND_ORDER_PROFILE.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d58520d330c6fe5e2c3a0eb58db904da898f3b6e/tools/hcsn/linear_work_scan_20261228/SECOND_ORDER_PROFILE.md) | 4001 | 67 | 是 |
| [second_order.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d58520d330c6fe5e2c3a0eb58db904da898f3b6e/tools/hcsn/linear_work_scan_20261228/second_order.py) | 2130 | 45 | 是 |
| [second_order_stem.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d58520d330c6fe5e2c3a0eb58db904da898f3b6e/tools/hcsn/linear_work_scan_20261228/second_order_stem.py) | 1708 | 31 | 是 |
| [test_second_order.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d58520d330c6fe5e2c3a0eb58db904da898f3b6e/tools/hcsn/linear_work_scan_20261228/test_second_order.py) | 5926 | 110 | 是 |

文件身份如下，机器可读副本见 [CONCURRENT_HCSN_DELTA.json](CONCURRENT_HCSN_DELTA.json)。

- `SECOND_ORDER_PROFILE.md`：Git blob `287ae5a1be9d54304b31fdff0a3baccfeea21ca7`；SHA-256 `7883c460a3b3fdcd76b2b02849b5e4cf77666ffe77632179702aa2cbdd32ddc8`。
- `second_order.py`：Git blob `94f65fe9bc2ba152ad2ada3e54c751b86e922108`；SHA-256 `f7bfa31a1827dc3699d50b1df47263456d906493a1c0682e3b1de435a74109a1`。
- `second_order_stem.py`：Git blob `3a391b1465b265a1ca64beca0d4616c56012bc84`；SHA-256 `c18e8ae28704f0f7235a92432533d70a282b14b66650f91fd0696bf88de92378`。
- `test_second_order.py`：Git blob `17abc258826462363ae91b28723a67d2f0ad0e07`；SHA-256 `7e64cabdd562a6fef0f4d27c15f3f823749e76b8a4e010f8689f09cc8cac4376`。

用于解释扫描的既有 `scan.py` blob 为 `a9508396c3a09e0757587867ced320cf1a786d59`。用于核对父类构造挂钩的上游模型 blob 为 `20f95ea5f7994ef2093e98267bae7ecf9dfd8b7e`；对后者本次只核对相关片段，未重新全文审计。

## 3. 二阶实现实际做了什么

### 3.1 状态递推与反向递推

对已经给定的五个系数序列，核心递推为

\[
b_t=d^b_t b_{t-1}+g_t a_{t-1}+r^b_t,\qquad
a_t=d^a_t a_{t-1}+r^a_t.
\]

设所有时点返回值所收到的直接余切为 \(u_t,v_t\)。正确总余切满足

\[
\beta_t=u_t+d^b_{t+1}\beta_{t+1},\qquad
\alpha_t=v_t+g_{t+1}\beta_{t+1}+d^a_{t+1}\alpha_{t+1},
\]

末端之外的余切为零。代码把时间翻转，并以 \((\alpha,\beta)\) 为坐标顺序，再调用同一个三角仿射扫描。输出的系数余切依次是

\[
(\beta_t b_{t-1},\;\beta_t a_{t-1},\;\beta_t,\;
\alpha_t a_{t-1},\;\alpha_t),
\]

初值余切为 \(d^b_0\beta_0\) 与 \(g_0\beta_0+d^a_0\alpha_0\)。静态检查中，这些坐标、时间移位及初值项与链式法则一致。

### 3.2 相对于已有 manual 执行方式的变化

既有 `scan.py` 的手写反向传播有 `once_differentiable` 限制。新增类去掉这一限制，保存原始系数和初值，以及实际返回的状态序列；反向传播内部使用可微 PyTorch 运算。因此在 `create_graph=True` 时，反向传播所需的输入与输出依赖可以进入后续求导图。它没有用一个与返回图脱离的中间状态假装保留二阶依赖。

这是支持 double backward 和 Hessian-vector product（HVP）的合理实现结构；本次仅确认公式和图结构，不以静态阅读代替数值测试。普通顺序 PyTorch 计算原本就可在相应光滑区域求高阶导数；新增贡献主要是让这套工作量线性的手写扫描反向传播具备二阶可微执行方式。

包装器检查非空 `[B,T,D]`、F32/F64、各张量形状、设备和 dtype 一致，以及 `[B,D]` 初值。它没有承担输出组合的状态合法性、预算、目标绑定或实际执行确认等 owner 职责。

### 3.3 完整 stem 接线确实存在

`SecondOrderStem._make_blocks` 生成 `SecondOrderBlock`；父类构造函数实际调用这个挂钩。新 block 从原有 `affine_coefficients` 取得系数，调用新增扫描，并返回状态、前态、boundary、events 和最终状态。输入初值转换没有主动 `detach`，因此跨 chunk 状态可以保持求导图。

该类使用现有投影与 head，保留参数布局。显式传入已有 `sequential` 或 `parallel` 模式时回到父类路径；新类的默认选择或 `second_order` 模式才进入新增扫描。没有证据表明本提交替换所有现有 `HCSNStem` 调用，也没有新增全语言模型的默认接线。

## 4. 扫描复杂度的准确边界

工作量线性的 pair-reduction `prefix_tree` 已存在于 `scan.py`。其三角仿射组合数满足

\[
C(1)=0,\qquad C(T)=T-1+C(\lfloor T/2\rfloor)<2T.
\]

因此对固定 batch 和通道数，前缀扫描是 \(O(T)\) 组合工作量；把 batch 和通道计入则是 \(O(BTD)\) 标量运算量。独立成对组合具有 \(O(\log T)\) 理想依赖层级。新反向传播复用这种扫描。固定方向 HVP 不等于构造完整稠密 Hessian。

这些结论依赖**各时点系数已经作为扫描输入给定**。实现仍包括 Python 递归、张量切片、翻转、拼接和多个算子调用。它没有给出融合 GPU kernel；本轮也没有新采集运行时间或峰值显存，不能从渐近工作量推出实际加速倍数。

HCSN 当前层系数可以依赖该层输入和权重。若系数依赖同一递推的前态，必须先因果地生成它们并保留依赖；这段反馈不会因后续采用前缀扫描而消失。预先冻结反馈系数会改变所求导的模型。

## 5. 测试文件设计与本轮执行证据

`test_second_order.py` 有三个测试方法，内容如下。本轮没有执行它们。

| 测试设计 | 实际比较对象与范围 | 不能据此直接声称 |
|---|---|---|
| 全部系数与初值 HVP | F32/F64；形状 `(1,1,1)`、`(2,3,2)`、`(2,8,3)`、`(1,17,4)`；五种系数及两个初值的输出、梯度和一个方向 HVP，与普通顺序递推比较；另检查旧 manual 的 double backward 拒绝 | 所有形状、所有方向或全 Hessian 已通过；任意物理状态均合法 |
| 独立数值 double backward | F64，`(1,3,2)`；PyTorch `gradcheck` 和 `gradgradcheck`，`fast_mode=False` | 非线性通道所有切换面上存在经典 Hessian |
| 完整两层 stem 和跨 chunk | width 8、两层、input dim 3、二维 MSE head；相同参数；输入 `(2,5,3)`；完整序列与 `2+3` 两个 chunk；比较输出、完整梯度向量及一个方向 HVP | 完整训练、长序列吞吐量、全部方向曲率或自然数据效果已得到验证 |

完整 stem 设计中共有 626 个参数，另有 30 个输入标量。HVP 的方向覆盖这些变量，但仍然是一个方向，不是逐列求整个 Hessian。辅助函数允许未使用输入并把其导数补零；这种补零本身不能证明每个输入都接入了计算图。顺序参考、数值差分和跨 chunk 比较是另外的检查设计，不能混为“所有参数接图”的独立门。

### 外部 51 项检查声明

`SECOND_ORDER_PROFILE.md` 引用了 `TrillionniumFoundation/hepta-papers` 内
`research/pft_fbsde_hepta/r17_risk_boundary_20261228/hcsn_second_order/`，声明有固定 CPU/F64 的 51 项检查，原始结果 SHA-256 为
`ea633cd4468bfcc6c665e06f5a23df416197a3768960e14809b572beff97ec7f`，并说明研究副本除导入外 AST 相同。

本次 connector 能识别该私有仓库，但取上述目录返回 `404 NOT_FOUND`，相关代码搜索也未返回结果。本轮没有取得原始回执、数组、依赖绑定或 AST 比较产物，故这些内容保留为**上游文档声明，未在本轮独立核验**。404 不证明材料在其他分支或路径不存在。四个新增文件本身不包含那份原始 51 项执行回执，也不包含可核查的吞吐量测量表。

## 6. 光滑性与一般 NDU 的关系

给定仿射系数的有限扫描是平滑的代数运算。但端到端 HCSN 系数还经过分段非线性。上游 profile 已指出：以 \(x=0.825-\mathrm{drive}\) 表示的 hit 在零点一阶连续，而左右二阶导数分别为 \(-3/2\)、\(1/2\)。对正时间、非负初态等相应条件，ready 对该通道的二阶导数也有非零跳跃。因此经典 Hessian 只能在满足光滑条件的分支内讨论；自动微分在连接点返回某个值，不能证明那里存在经典二阶导数。其他通道连接点及数值分支也需相应检查。

本轮 [一般 NDU 敏感度证明](GENERAL_NDU_SENSITIVITY_ZH.md) 给出的是所列 C1 和积分条件下的一阶 Fréchet 敏感度；这个新增 profile 不把该定理升级为一般 C2 定理。扫描的离散余切递推，也不能替代一般 BSDE 中由 `f_u` 与 `f_z` 驱动的随机伴随过程。

## 7. 与本轮训练、推理原型的实际关系

| 当前入口 | 已有使用方式 | 本增量是否接入 |
|---|---|---|
| `tools/hcsn/linear_work_scan_20261228/second_order_stem.py` | 显式 `SecondOrderStem` → `SecondOrderBlock` → 新扫描 | 是，完整 stem 构造入口存在 |
| `experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py` | 直接调用原有 `affine_coefficients` 的小型初态与反馈实验 | 否 |
| `experiments/multimodal_output_portfolio/initial_state_hcsn_sampling_20261228/model.py` | 继承前述模型，因果抽样动作与停止，直接使用原有系数函数 | 否 |
| `experiments/multimodal_output_portfolio/joint_clock_hcsn_20261228/model.py` | 同一前态上的四模态局部时钟及下一步反馈，直接使用原有系数函数 | 否 |
| `experiments/multimodal_output_portfolio/general_ndu_sensitivity_20261228/affine_bsde.py` 与 `qualify.py` | NumPy 解析 BSDE、正态与时间求积、有限差分资格 | 否，也不是 HCSN stem 调用 |

joint-clock 的分配、rates 和局部时间依赖演化中的状态及预算；当前抽样模型还包含实际路径 law。接入新的 stem 需要保留对应的全导数和 law 项，并重新核验模型身份与资格。新增扫描可以用于后续输入条件化子网络、曲率或隐式求导研究，但不能仅凭换一个 import 就宣称闭合整个反馈训练系统。

本次静态审阅未发现上述新增仿射递推、反向递推或显式 stem 构造中的实质公式不一致。它提供了可继续复用的组件；其独立执行证据、对本轮具体模型的适配、自然输出运行闭环及一般 NDU 的更广条件，仍须分别取得对应证据。
