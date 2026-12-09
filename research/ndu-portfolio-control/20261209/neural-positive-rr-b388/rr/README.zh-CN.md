# Positive RR v1：可接入的有界随机递归目标

本目录是独立理论及纯数学候选，不修改旧 `8×4×4` 实验，不自动投递神经任务。所选 profile：三期 `c=1/16,β=1`，终端 `g=E_Q[1/(1+k_native_joint)]∈[1/2,1]`，固定 cap `L=4`。

## 实际闭合的问题

人口 harmonic 递推 `f(EW)` 可用独立几何子树的 complement 乘积估计。无截断版本对人口 inverse utility W 无偏，但成本无硬上界。执行 v1 把子数截为 `min(N,5)`，对明确的 capped 递归目标 `J^4` 无偏；人口偏差严格单侧，`0≤W-J^4≤4.3050086678e-8`。每根最多125个完整输出、155次core；期望约1.187498输出、3.360699core。

这给出固定大量嵌套分支之外的一个具体估计方案。尚未解决全域 Hepta 核 totality、一般随机策略、负收入、神经 gradient gap 或保证训练成功。正 income 仍是资格 profile，不是已经证明合理的计算资源激励。

| cap L | 输出硬上界 | core硬上界 | 根 inverse 截断偏差上界 | 期望输出 |
|---:|---:|---:|---:|---:|
| 0 | 1 | 3 | 0.0702648970 | 1 |
| 1 | 8 | 14 | 0.0019598118 | 1.1764705882 |
| 2 | 27 | 39 | 0.0000547751 | 1.1868816525 |
| **4** | **125** | **155** | **4.3050086678e-8** | **1.1874980556** |
| 5 | 216 | 258 | 1.2105355140e-9 | 确切值见结果 |

这些是解析操作计数，不能推出实际统计方差、IO时间、wall time 或训练效果。

## 文件与运行

- `positive_rr.py`：冻结 profile、成本/偏差、辅助 shape、callback evaluator、tensor可用乘积、唯一因子登记、整树一阶surrogate。
- `components.py`：有理精确概率、成本和导数组件，无torch/神经调用。
- `COMPONENT_RESULT.json`：已执行纯组件回执和源哈希。
- `PROOF.zh-CN.md`：完整身份、成本分布、单侧误差和梯度边界。
- `PROTOCOL.json`：冻结数学profile和未来真实adapter合同。

在本目录执行 `python -B components.py` 可重生成同一纯组件JSON；神经路径与optimizer更新均为0。未来云端adapter应建独立目录、独立登记/seal，按本manifest复制依赖。

## API

1. 创建 `Profile((F(1,16),)*3,(F(1),)*3,(F(1,2),F(1)),4)`。
2. 在运行模型前调用 `draw_shape(profile,coin)`。`coin(address,trial,r)` 返回 `(bool,receipt_dict)`，使用独立于模型的owned stream。整个shape保留地址、注册概率与实际coin结果。函数不能凭receipt证明PRNG数学独立性。
3. 每条shape边从完整父状态live clone执行一次原core。`evaluate_exact` 提供Fraction callback参考；实际tensor adapter用 `product_value` 或 `retained_tree_value`。值测量可detach，训练clone不得断图。
4. 终端执行原STOP/decoder/emission及完整四模态写入/读回，随后full-Q叶值评价。实际每条输出仍受原服务预算约束；研究复制树另计成本。
5. `factor_bindings(shape,profile)` 返回 `edge_id -> (family,address)`，core-H每实际边一次，text/raw-media每实际leaf一次。`whole_tree_score_surrogate` 接收含 `edge_id,family,subtree,log_factor,outside_subtree_baseline` 的行。`retained_tree_value(...,replacement=(address,fixed_value))` 生成整受影响子树替换baseline。

纯 evaluator验证冻结shape、正包络和父状态未被子节点修改；它无法证明callbacks真实使用原模型、全部输出、正确信息集或total law。真实adapter仍需外部证据。

### 数值包络

节点函数对每个child单调。child区间 `[l_j,u_j]⊆[aM_next,M_next]` 的节点下端为 `M_t(1-∏(1-l_j/M_next))`，上端用u。每层可向外Q64舍入并与已知包络相交。叶子kernel/full-Q的向外界仍沿用原数值合同。解析截断偏差B与浮点包络是不同误差，不得省略其一。

### 四独立根的计划接口

父研究拟每个gradient case用4个独立RR roots，对根inverse值及gradient求平均；从每根固定child-0链选首叶，满足现有full_targets四独立完整路径守卫。相同固定输入可共享确定encoder图，模型创新和辅助shape分别独立。每case硬上界500输出/620core。

这里只有该接口计划，没有相应真实神经运行结果、样本量、alpha计划或参数更新。原service时间/cost与额外研究复制成本也不应混称。

## 实际组件证据

8个三期有限状态profile精确比对 capped Bellman多项式与 `E[T^L]`、直接概率导数与唯一分数导数、人口偏差与成本界。另一个展开的两期随机树组件含6种shape和156个joint world；whole-tree raw与合法baseline期望导数均为 `311170/632043`；错误按后代leaf复制祖先分数得到 `69745/140454`，负对照被检出。极端L4shape实际执行125次数学terminal callback和155次数学transition callback。

小两态模型的方差与导数差不推广成真实神经结论。

## 使用边界

cap定义保留所有到达上限的样本，不能对大树另行丢弃。统计单位是独立整根；不能把其叶子当IID。最终utility是population inverse均值的倒数，不能用 `E[1/T]` 替代。固定shape可展开乘积，但不能删除共享前缀依赖。

当前固定深度、外生shape下，每leaf边际有原路径律，所以平权leaf测度期望正确，仍非IID。此点不自动延伸到随机STOP或状态相关拓扑。

小值偏差B不自动保证小梯度偏差。可训练的诚实目标是 `J^4`；要声称population NDU梯度无偏，还需无截断导数交换与无界成本合同，或额外统一gradient-gap定理。
