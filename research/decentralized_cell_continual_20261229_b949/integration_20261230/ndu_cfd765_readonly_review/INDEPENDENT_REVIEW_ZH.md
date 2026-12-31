# cfd765：有限 belief NDU 与有限计数校准独立静态复核

## 结论与实际执行范围

固定审阅 `cfd765bee95f5beff7a4985ab5b9d11f890d0e39`，不是随分支移动的最新源码。读取两目录全部 41 份文件，目录记录的 Git blob 与逐文件返回的 blob 41/41 一致；另读取当前 `codex-rs/hepta-bellman-operator/src/lib.rs`、该目录 53 个文件的真实清单，以及现有 history/compiler 与 scalar enclosure 接口。

在文稿明确的共同目标、有限完整策略、共同不变盒和抽样条件下，未发现所列核心误差界或整数半径的确定数学错误。但当前交付是**有限理论、原生接口依据、独立 Rust 源与导出片段**：计数校准尚未注册到实际 crate；没有这六项测试的编译或执行回执，也没有自然数据校准、HIA 路线资格或端到端任务收益证据。

本次没有导入候选模块、运行候选 Python/Rust、编译、执行测试或调用模型。下面的边界数值为解析代入，不是运行结果。既有 root/peer 接受记录也不被重新计为实际实验。

## 1. 已独立核对的数学范围

[belief 文稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cfd765bee95f5beff7a4985ab5b9d11f890d0e39/research/ndu_portfolio_continuation_20261229/belief_ndu_encoder_theory_v1/source/BELIEF_NDU_ENCODER_AND_POLICY_V1_ZH.md)（blob `bbfb4f8322f1a6df8e24bb1c77dfb1150d316343`）要求完整可见历史策略、相同终止评分/费率/记忆更新、共同盒 `[-M,0]`，以及 `rho>lambda>=0`、`beta*M<=1`。它不允许控制者在一侧读取隐藏状态。终止实际评分需进入终止观察，不能在风险备份前擅自换为条件均值。

对 `F=w*u`、`F_i=w_i*v_i`，重新微分得到文稿式 (7) 的两类系数：
- 对 `dF_i` 的系数为 `c_u[1-beta*(v_i-mu)/z]`；
- 对 `dw_i` 的系数为 `u-c_u*mu+c_u*beta*(v_i²-2mu²+s2)/(2z)`。

因此 `0<=A_i<=C*(1+beta*M)`，`|B_i|<=M+C*beta*M²`。锥条件 `-M*w_i<=F_i<=0` 保证零质量处连续延拓；这一步没有偷偷假定正的最小分支概率。逐层求和确实给出 `L_D=M*A^D+B*sum(A^k)`。当 `A>=1` 时该常数可能随深度增长，文稿已明确保留这一限制；该界不证明 Bayes 梯度在稀有分支数值稳定。

同一完整策略下，初始 belief TV 与各阶段所有行的统一 TV 误差经首次分歧耦合相加。由此得到 `E=min(M,2*L_D*delta_path)`，再对同一策略空间两次三角不等式给 `2E+epsilon_plan`。共同盒中的备份压缩也支持文稿式 (16)–(17) 的统一 critic 残差与逐层近似贪心误差界。平均训练残差不满足这个统一残差前提。

[finite calibration 文稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cfd765bee95f5beff7a4985ab5b9d11f890d0e39/research/ndu_portfolio_continuation_20261229/finite_calibration_v1/source/FINITE_INPUT_CALIBRATION_AND_POLICY_V1_ZH.md)（blob `a62e3b8a608d8e4a889de7a456573e76d624f3a1`）对非空真子集的一侧 Hoeffding 界作并集，因补集已覆盖反方向，`(2^d-2)*exp(-2*n*epsilon²)` 无需额外乘二。共同事件的跨行并集不要求不同行独立，但每行固定样本数、行内 iid 与完整结果域必须实际成立。初始输入组与潜状态使用联合质量，避免除以最小输入组概率；目标是已观察输入后的条件效用平均，并非额外的一层未观察输入风险。

整数参考以 `log(2)<=25/36` 得 `A_int=25*(d+k)*Q²`、`B_int=72*n`，上整除和向上整数平方根只放宽半径。声明的 `d<=16,k<=63,Q<=2^20,n<=10^9` 使全部生产中间值适合 u64；失败预算先验证所有指数，再用共同单位减法，保留晚到非法指数的拒绝。未发现溢出或向内舍入反例。

## 2. 实际集成与资格缺口

| 对象 | 实际证据 | 不能据此声称 |
|---|---|---|
| 新计数半径 | 研究目录中的两个 Rust 文件 + `LIBRARY_EXPORTS_V1.rs.fragment` | 已注册、已编译或已执行的 crate API |
| 当前 crate | `src/lib.rs` blob `92eed2f687a1246bf3bce0ee528a775bdb103124` 无 `research_count_confidence`；真实 53 文件清单无该模块与测试文件 | 任意已有全 crate 测试覆盖了新增六项 |
| 资格计划 | 六个 test 函数、14 次 count 调用、8 次 budget 调用；`actual_calls=0` | 22 次实际成功调用 |
| 接受记录 | `ACCEPTED_SOURCE_MATHEMATICS_AND_INTEGER_REFERENCE`，compiler/test/HIA 三项仍为 null | 已有运行结果 |
| history 原生接口 | 两次决策；局部宽度 1–4、终止节点最多 128；声明的 objective/generator/observation/cost 绑定；输出 DENY_ALL | 真实 encoder/decoder、自然概率律、物理执行或授权 |

原件分别为 [资格计划](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cfd765bee95f5beff7a4985ab5b9d11f890d0e39/research/ndu_portfolio_continuation_20261229/finite_calibration_v1/source/QUALIFICATION_PLAN_V1.json)（`0512a26feeb84451c67d46070813498ffc5a4c1d`）与 [root 接受记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cfd765bee95f5beff7a4985ab5b9d11f890d0e39/research/ndu_portfolio_continuation_20261229/finite_calibration_v1/ROOT_ACCEPTANCE_V1.json)（`79c694ce0d09426c9d583a688bd4487246ac2f94`）。后者包含隔离测试授权；授权本身不是完成记录。

数值范围须精确区分：文稿引用的原 `MomentNduEstimateV1` 返回 `numerical_error_bound: None`，其点估计残差不能自动作为完整浮点误差界。不过仓库**另有** `moment_ndu_enclosure.rs`（blob `45011aa280621ab7a6e64a197b502bd4b74398d1`）提供 supplied binary64 数据所代表实数问题的独立包围，并声明 IEEE/渐进下溢等前提。这不是“整个仓库没有数值界”。实际使用有限校准公式时仍须绑定所选 solver/enclosure 的完整原身份与误差，且该包围不包含统计、模型、encoder 或投影误差。

## 3. 直接影响在线训练的未闭合条件

1. **轨迹不是自动的潜状态真值。** 校准需要对所有声明阶段/状态/动作/记忆行取得含相同语义标签的实际条件样本。工具调用、teacher 文本、正确分类、模型自报状态和伪计数都不能单独建立这些条件。遗漏行必须保留为 `n=0,e=1`。
2. **固定抽样前提不能替换为“用户越多”。** 自适应停样、同一轨迹中的相关片段、筛选成功样本不符合所证明的固定 n 行内 iid 门。需要新的真实抽样设计或另有适应依赖结构的证明，不能靠计数函数检查。
3. **同一事件只覆盖同一真实生成机制。** 在固定模型上反复选择 actor/critic 策略可由统一行事件覆盖；改变 decoder/HCSN 权重、encoder 分组、隐藏状态含义或目标后，旧 K 与旧校准事件通常失效。可预先冻结有限版本并共同分配概率预算，或为新版本重新建立适用校准。
4. **无最小概率界不等于每个罕见输入都准确。** 当前结论控制总体目标，不能提升为所有输入的条件质量保证。深度和行数的样本成本仍可能大到不可用。
5. **模型 NDU 改善不是已经测得的全系统收益。** 真实改进门必须覆盖新旧数值评价误差、自然模型差与物理费用差；这些未知量不能填零。该理论没有证明任意神经权重编辑比 BP 全面更优，也不证明 foundation model 全局收敛。

## 4. 一个需要消费端注意的精确标签边界

`research_count_confidence.rs`（blob `a5be1020c4de09030efa27d00adf5085671cc78e`）只有在 `z>=Q²` 的早期分支返回 `Saturated`；若二分本身最后返回 `a=Q`，返回标签仍为 `Statistical`。

静态代入 `counts=[2,0], failure_bits=1, radius_bits=1`：
`d=2,n=2,Q=2,A_int=300,B_int=144,z=3<4`；
二分所得 `a=ceil(sqrt(3))=2`，故半径 `a/Q=1`，而标签为 `Statistical`。

这是**保守但无信息的合法半径**，不是错误的置信保证，也未发现现有消费端据该标签错误放行。后续接线若要判断是否获得非平凡信息，应检查 `numerator<denominator`，不能把 `kind==Statistical` 等同于该条件；或另行明确定义标签并补原生边界回归。本审查未修改源，也未执行此例。

## 5. 最小下一步范围

最窄的工程资格是把已经冻结的两份新源和 exports 片段接到原 `hepta-bellman-operator`，核原项目约束、锁文件和所选实际环境，运行精确六项原生测试并保存原日志/返回码/源码前后身份；保留旧 unknown 测试的原状态。该资格只能闭合整数实现正确性与 crate 集成。

其后仍须由现有数据/来源/评价 owner 提供真实计数与语义身份、采样前提及所用数值包围。新增公共 count DTO 或非零 digest 不产生这些权利和证据。本审查没有注册新运行、重启旧科学作业或更改任何现有 owner。
