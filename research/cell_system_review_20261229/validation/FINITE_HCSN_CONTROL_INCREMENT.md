# 有限 NDU–HCSN 控制桥：固定主线增量审计

## 1. 范围、方法与结论

**语义截止固定为 `359ec021398d9a3ed51a0a3189682d4694173b02`，不追随后续 main。** 对照基线为 `cd2470e2dd81a8bdbd3ebbc26a2d49e86093b3c7`，审计目录为 `experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/`。固定树内共 28 个文件，相对基线全部新增；目录历史恰为以下四提交，四提交的变动路径均在该目录内。[固定 head][head]、[范围比较][delta]。

| 提交 | 本目录变动路径数 | 内容 |
|---|---:|---|
| `659343341d08ab3c1409cbc74e42614fec5b4741` | 3 | 有限控制核心、初始化模块、理论 |
| `adaf8ee2b71ded5848748a3bb28a9c30f3b0d1bd` | 6 | NumPy/SciPy 独立数值资格及原始结果 |
| `dc9200fae618b23ef5ff88bf3bfb05796b67a9cb` | 11 | 实际 Torch flow 桥、冻结源、Colab 产物与跨环境重放记录 |
| `26686f182825bc04f05d9030b76ac55ed90c1e3a` | 8 | 真正非正交基补充、README、补充冻结及总清单 |

**结论：已形成实际 HCSN 输出表 → 七维创新投影 → 凹的非 entropic 隐式 U 根 → 完整整数预算控制的可复查研究桥。** Colab 产物包含五个实际 flow/control 配置；非正交基补充正确区分了协方差投影与风险度量的坐标变换。在已声明、通过单调门的有限模型范围内，本次未发现需要回修的 P0/P1/P2 实质实现缺陷。[控制核心][control-solve]、[实际桥][torch-main]、[非正交补充][basis-code]。

这不是上一份 dynamic budget 审计的重复：上一模型是 entropic 八事件目标和五个 logits 的实际训练；**本模型改用未知非 entropic U/Z、整数动作全枚举、服务成本与可弃用余额，本批 `trained_parameters=0`。** 两份证据不能互借训练次数、目标值或最优性范围。[driver 定义][theory-driver]、[本批实际结果][torch-result]。

审计逐一读取了 28 个文件，包括全部源码、文档、JSON、六个日志及三个 NPZ。NPZ 仅用 Python 标准库读取归档/数组头和已有数值，核对形状、有限值、JSON 对应字段及哈希；**没有导入项目模块，没有执行 flow、求根、动态规划、训练、实验或 Rust 测试**。下文的执行数字均来自固定 head 留存的历史结果，本次只做源和产物审查。

## 2. 真实 flow 接入与有限控制契约

### 2.1 实际 HCSN 流没有被闭式 oracle 替代

`torch_bridge.load_flow()` 先校验 upstream `model.py`、`config.py` 的 SHA-256，再导入实际模块。固定依赖身份是 `1466940fc26191200410096cf40a2a9f9c02e963` 对应的稳定性修订；本次也核对了这两个源在 `359ec021…` 中的字节身份。[导入与 pins][torch-loader]。

`actual_table()` 调用真实 `affine_coefficients` 和 `renewal_scan`：冻结 drive `.825`、time-preactivation `0`，初态 `(b,a)=(1/4,4/9)`；服务 `s` 对应 `.05s/.8s` 的 dt 上下界，即局部时间 `.425s`。先为每个整数服务计数生成实际 boundary，再以固定满预算 boundary 校准输出；随后枚举所有 `i+j≤K` 的单坐标两阶段服务组合，核对 sequential/parallel scan 及 ready 平衡。四通道在该 profile 下相互独立，因此控制器可由这些单坐标表构造四维终值。[flow 表与拆分检查][torch-table]、[固定过程定义][theory-model]。

在主循环中，`actual=solve(p, table)` 的终值明确来自上述真实表，`analytic=solve(p)` 另用闭式表作对照。NumPy 控制器仍是同一有限 Bellman 算法；实际 flow 表与闭式表的两个运行结果接近，不能单独当作两个独立控制算法。[实际求解与对照][torch-main]。

这闭合了 **冻结 HCSN 数值流到有限 NDU 控制输入的接线**。它没有实例化并训练完整多层 stem，也没有自然 encoder/decoder 或在线外部工具效应。归一化端点随固定 `B` 校准，不能把不同 `B` 的归一化价值直接作为硬件效率比较。[范围与尺度][theory-model]。

### 2.2 余额、信息与动作空间

| 项目 | 实际实现 | 审计判断 |
|---|---|---|
| 早期动作 | 所有 `k∈Z⁴_+` 且 `sum(k)≤K`，不接收尚未揭示的截止/目标。 | 没有预设四坐标对称；`simplex_states` 覆盖完整有限集合。[状态枚举][control-states] |
| 晚期反馈 | 未截止后揭示目标 `J`，选择 `ℓ≥k`、`sum(ℓ)≤K`。 | 剩余额度为 `K−sum(k)`，允许不花完；不同目标可以选择不同 `ℓ`。[晚期求解][control-solve] |
| 预算图 | 对 `G(ℓ,J)−c sum(ℓ)` 做按总计数逆序的后继最大值，再求一次晚期根。 | 图上的加一边只是枚举同一次晚期动作，不增加 BSDE 时间步。[代码注释与循环][control-solve] |
| 服务成本 | `c=service_cost*B/K`；早期成本 `c sum(k)`，晚期成本 `c(sum(ℓ)−sum(k))`。 | `roots` 的 reward 按 `1/dt` 转成每期 driver，累计成本与理论一致。[单位成本][control-profile]、[策略评价][control-evaluate] |
| 八个 successor | 四个截止终值，加四个给定 `J` 的晚期最优值。 | 根 law 固定；早期不预见 `D/J`，晚期按已揭示历史反馈。[根聚合][control-solve] |
| 强基线 | 等待固定 `k=0`；blind 完整枚举所有 `(k,ℓ≥k)`，但晚期动作不得依 `J`。 | blind 保留同一评价 filtration，并非把效用的风险信息一起删掉。[blind 实现][control-blind]、[理论基线][theory-control] |

和无服务成本的 dynamic 模型不同，这里不把晚期动作固定成“余额全部给目标”。例如实际 `K=8,B=1` 的最优晚期目标计数为 7；`K=12,B=2` 为 9，均保留未用预算。这是声明成本下的合法结果。[实际配置结果][torch-result]。

## 3. 七维创新、非正交协方差与风险度量

### 3.1 主 profile 的完整事件风险

八个正概率事件为 `(D,J)`。`event_law()` 构造截止创新、三个目标对比和三个交互项，共七维，理想实数下均值为零、协方差 `Σ=ΔI₇`；加常数列后张成全部八事件变量。这里“七维”是事件创新空间的维数，**不是七族细胞的 kernel 或角色数量**。[事件 law][control-law]、[完备性推导][theory-noise]。

`projection()` 对创新中心化，以实际 `Σ=(Ξᵀ diag(p) Ξ)` 解线性系统；得到 `m=Yp`、`Z=Y diag(p) Ξ Σ⁻¹` 和重构余项。它没有在一般投影函数中写死除以 `Δ`。最小特征值不满足数值正定门时拒绝；主随机 profile 要求内部截止概率。晚期给定目标后没有新随机创新，直接使用 `Z=0` 的确定性 profile，不对零协方差求逆。[实际投影与门][control-projection]、[晚期调用][control-solve]。

deadline-only 消融只取第一列，余项通常非零，其 driver 不再惩罚剩余目标风险。固定 K12 消融产物的最大余项方差约 `0.628786266969`；因此不能把该消融当作完整七维风险替代品。[消融结果][local-ablations]。

### 3.2 真正非正交变换已补充，公式和代码方向一致

最初 `projection_checks()` 只用不同尺度乘各正交列，测试的是 **非单位正交基**；该操作不产生非对角协方差。新增 `basis_change_check.py` 则使用可逆上三角矩阵 `A=diag(.5,.75,1,1.25,1.5,1.75,2)+.15*superdiag(1)`，令事件行矩阵 `Ξ'=ΞA`。[原缩放检查][independent-projection]、[补充矩阵与检查][basis-code]。

按源码采用的行向量约定：

- `Σ'=AᵀΣA=ΔAᵀA`；
- `Z'=ZA⁻ᵀ`；代码 `solve(A,Z.T).T` 与这一方向一致；
- 重构项保持 `Z'Ξ'ᵀ=ZΞᵀ`；
- 保持原风险目标需要使用 `||Z'Aᵀ||₂`，等价于对 `Z'` 使用度量 `AᵀA`；直接使用 `||Z'||₂` 会更改 driver。

补充的 128 例已保存结果为：非对角协方差最大值 `0.1312500000000001`；协方差误差 `8.881784197001252e-16`；`Z'` 变换误差 `4.440892098500626e-16`；重构误差 `1.3322676295501878e-15`；修正风险度量后的根值误差 `1.1102230246251565e-16`。故意不修正度量的最大根值变化为 **`0.11068467114378672`**，负对照有实际辨识力。本次读取 NPZ 中已有 original/corrected/unadjusted values，所得差值与 JSON 一致。[补充结果][basis-result]、[补充数组][basis-array]。

**这里没有当前实现缺陷，但有清晰的扩展边界：** 主 `Profile` 只暴露标准化 complete/deadline 两种基，`solve()` 仍使用该基下的 Euclidean norm；补充检查是在相同 successor 上验证投影及单步根值保持，没有运行任意非正交坐标下的完整控制器。若未来允许外部传入 `ΞA`，却仍在 `finite_control.py` 的根调用中使用未经变换的 `norm(Z')`，就会改变风险目标，且原单调门也需按相应 driver/对偶度量重新推导。不能把当前结果写成“任意基下不改 driver 即完整控制不变”。[主 API 与根调用][control-profile]、[补充风险对照][basis-code]、[README 已有说明][readme-basis]。

## 4. 根、单调门、有限最优性与误差范围

driver 是 `f=r−ρu−λ logcosh(u)−β(sqrt(1+||z||²)−1)`，约束 `ρ>λ≥0`、`β≥0`。隐式方程写成 `H(u)=(1+Δρ)u+Δλ logcosh(u)=v`，其中 `v=m+Δ(r−β penalty(z))`。`H'≥1+Δ(ρ−λ)>0`，理论给出的正负 `v` 根区间与 `roots()` 的保护 Newton/二分实现吻合；没有以已知解析 U/Z 作为输入。[driver 与根理论][theory-driver]、[根实现][control-roots]。

主随机步的充分单调门是 `1−Δβ max_e ||Σ⁻¹ξ_e||₂>64*eps`。默认配置实际余量为 `0.3149556844366094`；`root_slope_lower=1.125`，故单步 sup 范数常数界为 `C≤8/9`。增大默认 `β` 至 `.45`、将截止概率改为 `.001`、使用奇异协方差或违反 `ρ>λ`，都有已保留的拒绝例。[准入门][control-gate]、[负例][independent-utility]、[数值结果][local-utility]。

固定动作的单步根及固定策略递归效用具有理论凹性；`max` 控制一般不保凹，不能把固定策略风险厌恶推为最优值对所有参数或输入全局凹。[凹性范围][theory-monotone]。

晚期求解可先最大化 `G(ℓ,J)−c sum(ℓ)`，因为 `H⁻¹` 严格递增。逆序预算图覆盖每一个可行终计数；再由根算子逐坐标单调，对全部早期动作取最大，取得该 **两日期、固定八事件 law、有限整数动作** 下的确定性历史反馈最优值。整数集合不凸，最优动作可能不唯一，也未强制对称。`root_control_gap=0` 只是已存数组上 argmax 的一致性诊断，不能单独替代理论或独立动作树。[全枚举证明][theory-control]、[argmax 与诊断][control-solve]。

误差报告按 `E₀≤C r₀+C² r₁`、策略差距 `≤2E₀` 预算两层求根残差。Colab K12/B1 的预算约为 `2.0079411384628017e-13`，K24/B1 约为 `2.0132044179869507e-13`；字段名明确带 `exact_aggregation`。这些数值**以终值与聚合精确为条件**，未包含实际 flow 误差、全部 F64 舍入或连续控制离散化误差。[预算实现][control-solve]、[误差理论][theory-error]、[实际根诊断][torch-k12]。

连续份额的 `O(1/K)` 界基于分别向下舍入 early 和每个目标下的 late 增量，预算保持可行；继续分支每坐标份额误差至多 `2/K`。所给界只覆盖同一个固定两期模型，可很松，不表示 K24 已等于连续最优值。理论只保证整倍数嵌套网格的价值单调；代码核对 `(3,6)、(6,12)、(12,24)`，没有把任意相邻 K 当成嵌套。[舍入界][theory-error]、[网格资格][qualify-control]。

## 5. 独立数值与真实执行证据

### 5.1 必须区分的四层证据

| 层次 | 已保留的执行结果 | 独立性边界 |
|---|---|---|
| 标量根参考 | 256 个主 roots 对独立 Brent；最大差 `7.993605777301127e-14`。 | 独立根算法及另写稳定 logcosh；仍采用同一声明 driver。[源码][independent-roots] |
| 小预算完整动作树 | complete K2/K3/K4，及 deadline K3；每组比较全部 early 动作价值；最大差 `4.5630166312093934e-14`。 | 单独生成状态、终值、创新、晚期动作和 Brent 根；不用主 DP/终值/projection helper 形成参考。标准化基下除以 `Δ` 有依据。K12/K24 没有对应的独立全树执行证据。[独立树][independent-tree] |
| 导数、凹性及投影检查 | 3072 个坐标导数最大差 `2.2331941851305714e-11`；384 组单步及固定策略混合凹性检查；128 组投影。 | 坐标差分和凹性采样仍调用同一 `projection/roots`，属于一致性和数值资格；采样不代替全局证明。原对角缩放不能算真正非正交测试。[检查代码][independent-utility] |
| 实际 flow 与跨环境重放 | 五个 Colab 实际表/控制配置；另有 ROG 对这些表、数组和策略的重放。 | Torch 表对闭式是不同流计算路线；两侧 NDU 控制用同一 `solve`。ROG 记录也明确“same Bellman algorithm”，没有新 Torch 执行，不能称独立 Bellman oracle。[桥接对照][torch-main]、[重放范围][replay-review] |

本地 NumPy/SciPy 结果为 Python `3.12.16`、NumPy `2.3.5`、SciPy `1.17.0`，`all_passed=true`，记录约 `5.925338399` 秒，并明确 `torch_flow_executed_in_this_run=false`。这次本地资格不能替代之后的实际 flow 执行。[本地原始结果][local-result]。

### 5.2 实际 Colab 的五个配置

| K | B | 全部早期状态数 | 单坐标两期拆分数 | 实际最优 early | 实际根价值（约） |
|---:|---:|---:|---:|---|---:|
| 4 | .25 | 70 | 15 | `[0,0,0,0]` | −0.336402338153 |
| 8 | 1 | 495 | 45 | `[0,0,0,0]` | −0.381262580326 |
| 12 | 1 | 1820 | 91 | `[0,0,1,1]` | −0.380369259839 |
| 12 | 2 | 1820 | 91 | `[0,0,0,0]` | −0.432905722610 |
| 24 | 1 | 20475 | 325 | `[1,1,1,1]` | −0.373143739613 |

五组累计 567 个单坐标拆分组合、24,680 个 early 状态/动作。数据来自 `TORCH_QUALIFICATION.json`，对应 NPZ 的 15 个数组保存了每组实际输出表、全部根值和七维 Z；本次核对 NPZ 最大根值、形状和 JSON 值相符。[五组结果][torch-result]、[实际数组][torch-array]。

从已存五组字段汇总：boundary 半群误差、parallel scan 误差、ready 平衡误差均不超过 `1.1102230246251565e-16`；实际表对闭式最大误差 `1.6653345369377348e-15`；所有动作价值最大差 `1.4432899320127035e-15`；Z 最大差 `1.777224201138239e-15`；固定策略评价误差不超过 `1.1102230246251565e-16`。[实际资格结果][torch-result]。

执行记录为 Python `3.13.18`、Torch `2.14.1+cpu`，实际 tensor 创建使用 float64、CPU；Torch 资格耗时约 `6.823392176` 秒，transport 总耗时约 `7.562969454` 秒。回执记录单 CPU affinity、线程数 1、2 GiB 地址空间硬限、120 秒子进程超时、峰值 RSS `264252 KiB`。这是该次执行的资源记录，不是逻辑服务 B 到硬件成本的校准。此批报告没有单列云端 NumPy/SciPy 版本，不从其他批次补填。[运行回执][run-receipt]、[实际 tensor 与线程设置][torch-table]、[资格头][torch-result]。

本批没有优化器、反向传播或可训练 allocator，`trained_parameters=0` 与源码一致；不能挪用上一 dynamic 实验的 12 次训练作为本桥的训练结果。[实际入口][torch-main]。

### 5.3 保留零增益与同目标消融

本地 K12 主配置：最优价值 `−0.38036925983944037`，等待价值 `−0.38112016857427977`，增益 `0.0007509087348394061`；无 J 反馈基线完整枚举 125,970 对动作，价值 `−0.6716999941235293`。K24 相对等待的增益约 `0.007976428961643633`。[K12/K24 原始行][local-k12]。

K2/3/4/6/8 中等待已经达到整数最优，零增益全部保留；不能套用旧 entropic 连续内点模型的“所有内部 hazard 都严格改善”结论。deadline-only 消融在共同完整风险目标下恰好得到同一最优价值，主策略优势为 0；`β=0` 消融选择等待，在共同主目标下的差约 `0.000750909`。不同 driver 的各自原始价值不在同一评价尺度。[消融与粗网格记录][local-ablations]、[共同目标评价代码][qualify-control]。

## 6. 源与产物身份核查

### 6.1 原冻结与补充冻结相互独立、均匹配

本次对固定 Git blob 重算 SHA-256：六个原冻结文件与 `SOURCE_FREEZE.json` 完全一致；补充的六项文件/产物与 `SUPPLEMENTAL_FREEZE.json` 一致；补充及 source verification 引用的主 freeze SHA 均为 `7d38ce10bbb59d861ebdd112c189ee7be09fffac3a89b0822192604ab8570961`。[原冻结][freeze]、[补充冻结][supplement]。

| 核心/资格源 | SHA-256 |
|---|---|
| `finite_control.py` | `640a638a72815344d269f831420de1b4478f845ce7db7c0d6d4269e7b4c25261` |
| `independent_checks.py` | `ed80cc438bbd32cf2babc322ddebe1d7292e7285742347005b617e46e936426d` |
| `qualify.py` | `54be5808cf8853830530d336b3d857c87d51655b383288cf5b7d067feedc69fc` |
| `torch_bridge.py` | `b451ba46889b1a22f6aaad33437047d0160bde80539509c488edd4b28ba60c68` |
| `basis_change_check.py` | `62c14e23254dbdf55b9482f653d1067e83572cf6a094ca9e750a79328edc0d1b` |
| `THEORY_ZH.md` | `e42bfd1bc6e735aafd0a55bf4e0b9a691b5525e0ab6908b2f393e27689392334` |
| `__init__.py` | `25eec6a0c64b59c51a303c3eda7b6594dddcd5a812f34d0f2c5881cfea32aaa5` |
| upstream `model.py` | `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3` |
| upstream `config.py` | `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e` |

`RUN_RECEIPT` 的八个源身份、`SOURCE_VERIFICATION` 的八个源 SHA、`ARTIFACT_REVIEW.records` 中相应项均与固定树吻合。本地 NumPy、Colab Torch、非正交补充三份资格文件各自登记的源码 SHA 也全部匹配。[源验证][source-verification]、[原始审查记录][artifact-review]。

原 freeze 的 `torch_executed=false` 是执行前状态，后来的 manifest 专门记录 `subsequent_cloud_execution.all_passed=true`。不能据前者误报“最新无 Torch 执行”。另一方面，非正交补充在原 Colab 八源清单之外，其资格来自独立保存的本地批次，不能冒称已随五个 Colab 配置执行。[冻结状态][freeze]、[后续执行字段][manifest-cloud]、[补充记录][supplement]。

### 6.2 公开文件核验结果及可复核边界

- 总 manifest 的 27 项（自身另计）全部与固定树字节数及 SHA 相符，总计覆盖 28 文件。
- `ARTIFACT_REVIEW.qualification` 与独立保存的 `TORCH_QUALIFICATION.json` 内容相等；其 transport 与去掉 `source_identities` 的运行回执内容相等；13 项 records 均与对应公开源/日志/结果匹配。
- `INDEPENDENT_REVIEW` 中六个复制产物的字节数与 SHA 均匹配。ROG job `1a2c0d71967-49c7-13738` 的既有 provenance 记录 succeeded/exit 0；这是留存记录，不是本次查询远端 job 或重放。[重放身份][replay-provenance]。
- 三个 NPZ 已逐项读取归档数据：本地控制 32 数组、Colab 15 数组、非正交补充 7 数组，合计 54；均为数值数组。其形状、已有策略/价值字段与相应 JSON 相符。六个日志已读取，三份 stderr 均为空，stdout 与各资格摘要一致。

上述核验依据为 [总清单][manifest]、[产物审查][artifact-review]、[跨环境记录][replay-review] 及对应原始文件；它们不等于本次重新完成数值实验。

| 主要产物 | 字节数 | SHA-256 |
|---|---:|---|
| `results_colab_v1/TORCH_QUALIFICATION.json` | 11122 | `81b9a1a2e7cbfcbdf46308875a331c531c0e074b14ff6908d9383e77b01a247b` |
| `results_colab_v1/TORCH_FLOW_CONTROL.npz` | 523798 | `b3542717a4058f19bb1827fcd77be5ff079ebfffd0b9f40909fc9f2c847b3414` |
| `results_local_v1/QUALIFICATION.json` | 28027 | `9058ae0bdfc434618f86aebc692745d25502a8684acbfa760baaf6cb92611d29` |
| `results_local_v1/FINITE_CONTROL.npz` | 539568 | `8187641450957eeee6ce3031455b4efbed9881e229b07aef5ca1846826b41fac` |
| `results_basis_local_v1/BASIS_QUALIFICATION.json` | 1480 | `e3e64f962b5539a138bfebbdfa4a75efb129663c70b422e481d02c5d0b4398bb` |
| `results_basis_local_v1/BASIS_CHANGE.npz` | 18704 | `6cef76cab97f91b1371ac7dabb3c2499682fa9997faacae1eaa157346f155a69` |

需保留一项可复核范围限制：28 文件中没有原始结果 ZIP 或执行输入 bundle 本体。`raw_zip_sha256=40003456001f98197d123dd41e583110289cd2cc428af47ef25c2cbe3b3f23a1` 在 manifest 与跨环境审查记录中一致；输入 bundle 的 `91a6ba6b9b00891e728e72a9a2ae8c64156a698f0c639d85d5a9389a892a0cba` 也在两份 transport 记录中一致。本次能重新哈希公开源、展开结果及 NPZ，**不能仅靠这些引用重新哈希未收录的两个原始压缩包，也未独立重建 transport 资源强制执行器**。这没有造成已发现的公开源/产物不匹配，但应区别于上一 dynamic 目录确实提供公开 ZIP 的情况。[回执][run-receipt]、[归档引用][manifest-cloud]。

## 7. 全 28 文件覆盖清单

路径均相对本次审计目录；字节数来自固定 Git blob。此清单与总 manifest 分组一起覆盖全部文件，没有以 README 摘要替代代码或二进制产物阅读。[总 manifest][manifest]。

| 文件 | 字节数 | 审阅内容 |
|---|---:|---|
| `ARTIFACT_MANIFEST.json` | 6660 | 27 项哈希、分组、后续执行身份 |
| `README_ZH.md` | 3079 | 结论、零增益、协方差/度量限定 |
| `SOURCE_FREEZE.json` | 2369 | 六源、上游 pins、初始执行状态 |
| `SUPPLEMENTAL_FREEZE.json` | 1266 | 补充六项与主 freeze 关联 |
| `THEORY_ZH.md` | 8530 | 根、单调、凹性、控制最优性、舍入界 |
| `__init__.py` | 76 | 模块范围声明 |
| `basis_change_check.py` | 3110 | 真实非正交基与度量负对照 |
| `basis_local_v1.stderr.log` | 0 | 空 stderr |
| `basis_local_v1.stdout.log` | 351 | 与补充结果指标一致 |
| `finite_control.py` | 11199 | law、covariance、门、根、预算 DP、基线与策略评价 |
| `independent_checks.py` | 7863 | 独立根/动作树和一致性检查的边界 |
| `qualification_local_v1.stderr.log` | 0 | 空 stderr |
| `qualification_local_v1.stdout.log` | 147 | 本地资格完成摘要 |
| `qualify.py` | 5179 | 网格、消融、扫描、结果保存、执行范围 |
| `results_basis_local_v1/BASIS_CHANGE.npz` | 18704 | 七个已存数值数组、变换与价值差 |
| `results_basis_local_v1/BASIS_QUALIFICATION.json` | 1480 | 补充指标与源 SHA |
| `results_colab_v1/ARTIFACT_REVIEW.json` | 15263 | 内嵌报告、transport、13 项源/产物 records |
| `results_colab_v1/INDEPENDENT_REVIEW.json` | 3109 | 五组同算法跨环境重放与复制哈希 |
| `results_colab_v1/REPLAY_PROVENANCE.json` | 357 | 留存 ROG job 与范围声明 |
| `results_colab_v1/RUN_RECEIPT.json` | 2302 | 八源身份、运行状态与资源记录 |
| `results_colab_v1/SOURCE_VERIFICATION.json` | 1542 | 八源 SHA 与主 freeze 关联 |
| `results_colab_v1/TORCH_FLOW_CONTROL.npz` | 523798 | 五组十五个已存输出/根值/Z 数组 |
| `results_colab_v1/TORCH_QUALIFICATION.json` | 11122 | 五组实际 flow/control 结果、零训练 |
| `results_colab_v1/torch_bridge.stderr.log` | 0 | 空 stderr |
| `results_colab_v1/torch_bridge.stdout.log` | 59 | 实际资格完成摘要 |
| `results_local_v1/FINITE_CONTROL.npz` | 539568 | 32 个已存控制数组、策略/价值字段 |
| `results_local_v1/QUALIFICATION.json` | 28027 | 独立数值、七网格、消融、16 项探索扫描 |
| `torch_bridge.py` | 5596 | 实际上游调用、整数输出表、控制重求与资格门 |

## 8. 对主线进度的准确更新

本增量允许把 CTRL/HCSN 研究进度更新为：**“凹的非 entropic 有限 NDU 已桥接到固定真实 HCSN flow，并有完整整数预算控制、完整七维事件风险、源绑定的实际 CPU 执行、独立小树数值和非正交度量补充证据。”**

仍需分别保留：七族生产运行时/owner 接入、一般多期或连续随机过程、未知或动作依赖 law、自然多模态质量、真实硬件预算和学习闭环的缺口。本批训练为零，不能据此新增 LEARN 训练完成项；控制全局最优仅针对声明的有限模型，不能升级为通用高维 NDU 或大模型全局最优。

本次没有源补丁，也未改动其他报告。原 `NDU_MAIN_INCREMENT.md` 保留 `cd7b07de…` 范围；`DYNAMIC_PORTFOLIO_INCREMENT.md` 保留 `79313411…` 范围，本报告单独补充 `359ec021…` 的有限控制桥。

## 固定源索引

[head]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/359ec021398d9a3ed51a0a3189682d4694173b02
[delta]: https://github.com/TrillionniumFoundation/hepta-private-ci/compare/cd2470e2dd81a8bdbd3ebbc26a2d49e86093b3c7...359ec021398d9a3ed51a0a3189682d4694173b02
[control-profile]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/finite_control.py#L8
[control-roots]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/finite_control.py#L45
[control-law]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/finite_control.py#L75
[control-projection]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/finite_control.py#L87
[control-gate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/finite_control.py#L102
[control-states]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/finite_control.py#L111
[control-solve]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/finite_control.py#L129
[control-blind]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/finite_control.py#L178
[control-evaluate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/finite_control.py#L198
[theory-model]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/THEORY_ZH.md#L3
[theory-noise]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/THEORY_ZH.md#L24
[theory-driver]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/THEORY_ZH.md#L46
[theory-monotone]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/THEORY_ZH.md#L71
[theory-control]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/THEORY_ZH.md#L94
[theory-error]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/THEORY_ZH.md#L122
[torch-loader]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/torch_bridge.py#L17
[torch-table]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/torch_bridge.py#L35
[torch-main]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/torch_bridge.py#L63
[basis-code]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/basis_change_check.py#L11
[basis-result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_basis_local_v1/BASIS_QUALIFICATION.json#L1
[basis-array]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_basis_local_v1/BASIS_CHANGE.npz
[readme-basis]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/README_ZH.md#L32
[independent-roots]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/independent_checks.py#L12
[independent-projection]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/independent_checks.py#L38
[independent-utility]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/independent_checks.py#L59
[independent-tree]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/independent_checks.py#L112
[qualify-control]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/qualify.py#L18
[local-result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_local_v1/QUALIFICATION.json#L1
[local-utility]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_local_v1/QUALIFICATION.json#L42
[local-k12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_local_v1/QUALIFICATION.json#L487
[local-ablations]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_local_v1/QUALIFICATION.json#L640
[torch-result]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_colab_v1/TORCH_QUALIFICATION.json#L1
[torch-k12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_colab_v1/TORCH_QUALIFICATION.json#L168
[torch-array]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_colab_v1/TORCH_FLOW_CONTROL.npz
[freeze]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/SOURCE_FREEZE.json#L1
[supplement]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/SUPPLEMENTAL_FREEZE.json#L1
[manifest]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/ARTIFACT_MANIFEST.json#L1
[manifest-cloud]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/ARTIFACT_MANIFEST.json#L181
[source-verification]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_colab_v1/SOURCE_VERIFICATION.json#L1
[artifact-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_colab_v1/ARTIFACT_REVIEW.json#L1
[run-receipt]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_colab_v1/RUN_RECEIPT.json#L1
[replay-review]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_colab_v1/INDEPENDENT_REVIEW.json#L1
[replay-provenance]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/359ec021398d9a3ed51a0a3189682d4694173b02/experiments/multimodal_output_portfolio/finite_ndu_hcsn_bridge_20261229/results_colab_v1/REPLAY_PROVENANCE.json#L1
