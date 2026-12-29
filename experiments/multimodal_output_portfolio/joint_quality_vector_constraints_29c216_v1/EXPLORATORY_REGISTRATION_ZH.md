# 新探索性研究的验收语义：不依赖全局未执行断言

## 1. 可以建立新协议，但不能补造旧 V1 的 false

旧 hardfloor V1 的 entry 明确要求 same_profile_previous_scientific_execution 为 false。本工作流没有足够的全局 registry 覆盖来证明它；报告缺少 627 件的观察并不能证明未发生任何同 profile 执行。因此旧源、旧门、旧 manifest 和未获本工作流运行准入的状态原样保留。也不能据本工作流未发起，声称任何其它工作流从未运行。

可以另建**探索性、条件性、完整披露历史不确定性的新研究协议**。原因是其科学问题不同：在给定已曝光数据、指定起点与预算下，预先固定的新质量约束方法产生什么完整结果，而不是证明全球首个运行或无既往曝光。前者不逻辑依赖后者。

这不是重写旧 source gate，也不替代 runtime 所有权、账户权限、source admission、资源门或 root 的唯一实际启动权。新代码不能指向旧 V1 manifest 后把 unknown 变 false；本包注册检查明确拒绝旧 a1fb3de2… 身份。

## 2. 新协议的三个分离层

### A. 规范层

先固定用户到底要什么。若外部效用已校准并认可成本/风险 tradeoff，J 上升而 H 下降可能合法。若用户还要求某些质量不退步，才加入四质量地板。这一要求应在 candidate 看结果前写入，不能把它宣称为 NDU 理论的一般必要条件。

外部偏好校准失败、质量约束不可行、优化器实现有误必须分别报告。一个实测目标 tradeoff 不能单独证明三个问题中的其它两个。

### B. 方法与观测层

冻结 source/profile、input/target/owner/utility/fee 身份、训练与报告角色、全部候选/步长/停止规则、normal 接口、完整结果保全及资源上限。source 的形成可以明确受先前结果启发；注册时间只声称“先于本次新授权 launch”，不伪装整个研究从未看数据。

报告必须包括：

- global_registry_coverage = incomplete_unknown；
- same_profile_prior_execution = unknown_not_proved_absent；
- known_missing_registry_count = 627，并限定为既有 operator 观察中的报告值，本模块不重新盘点；
- global_first_execution / new_unexposed_holdout / population_generalization 的 claim 全 false；
- 原数据曝光、已有失败、已知同源/近似方法运行及未知范围；
- 每个实际开始的候选、拒绝、负结果、异常前缀与被中止阶段；
- 本次是否执行、实际 key/job、source/inputs/normal 原件；未知状态不伪报成功或未运行。

“探索性”不是缺少完整保全的理由，也不允许只保留表现好的候选。

### C. 执行权限层

必须有 root 对**新 source、协议和 key** 的实际授权；还要有真实 host/runtime ownership、资源和完整输入准入。API 不调用 H，也不把 metadata 里的布尔值当成已经读过远端原件。独立 consumer 必须读回这些实际凭据。

针对本 operator 的**同一个精确 key**，可以维护完整 create-only 控制记录。如果该 key 已发出或状态 UNKNOWN，必须先按原请求读回/对账，不能自动再跑或换 key 掩盖同一不确定尝试。这个有界本地去重义务不要求一个已经不可获得的全球不存在证明。

## 3. 可执行接口与拒绝条件

source/exploratory_registration.py 的 validate_registration 只消费三个对象：

1. registration：新 profile 的完整不可变研究约定；
2. authorization：root 对相同 source/profile/key 的原始授权，以及独立 runtime/resource 凭据；
3. launch_observation：该 operator 对该精确 key 的完整控制观察。

它可以在全球历史 unknown 时返回条件性 metadata admission，但在以下任一情形拒绝：

- 使用旧 V1 manifest 或旧 profile；
- 声称 global-first、新 holdout、总体泛化，或追认旧 V1；
- 缺失任何实际 pin；
- 把评价用于选择，或未披露 prior motivation；
- 未承诺失败/负结果完整保全；
- source/profile/key 与授权不一致；
- runtime 权限未独立准入；
- 同 key 已发出、UNKNOWN 或本地控制日志不完整。

返回值不启动任何进程、不导入候选、不修改原 entry，也不自行判定账户所有权。模板中的 null 和 execution_authorized=false 保持拒绝，不是待运行的假成功 binding。

## 4. 统计解释

在已曝光开发输入上，可以比较完整、可重复定义的函数值、质量地板、工作成本、梯度接口和方法失败模式。不能因此声称新分布上的提升、独立 participant 证据、无选择偏差或未知 encoder 预训练无污染。

既有 48 个评价样本已被观察，不能因改 profile 名称重新变成 holdout。原两 development 输入也不变成 prospective。未来若需要确认性验证，要另建未接触的数据来源、固定 protocol 与适当统计设计；本片不提供或读取这种数据。

新的负结果同样有方法信息：约束冲突、没有稳定 face、方向误差不足、hard threshold 未跨越、候选真实硬质量不满足、资源无法准入。它们不支持随意重新校准偏好或搜索更多步长直到出现正增益。

## 5. 当前交付状态

数学与四个核心接口是 source-only；没有实际模型、几何求解、区间、梯度或资格运行。由于本地 environment offline，最终本地 SHA、AST 和 ZIP 组包尚待 root 在独立可用 namespace 逐字核验。完整 UTF8 源与文稿可通过不可变 Git blob 交付；这只保证保存了这些 source bytes，不是运行资格。

所以答案是：**此新验收语义足以建立一项诚实、独立的探索性方法研究，不依赖无法证明的全球未运行断言；完整训练实际仍须补齐本片接口所列证据、最终 outer 与正常资源授权。** 旧 V1 的 gate 和历史不被修改。
