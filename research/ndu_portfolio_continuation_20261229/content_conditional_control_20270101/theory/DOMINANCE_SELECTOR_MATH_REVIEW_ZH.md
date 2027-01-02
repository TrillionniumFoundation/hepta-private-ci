# 九根离线评价路径：独立数学静审

状态：**STATIC_MATH_AND_RESPONSE_CONTRACT_REVIEW_PASS**。本记录是代码/数学静审，不是新实验结果，也不授予 owner commit 或 production adoption。

## 审阅绑定

目录 research/ndu_portfolio_continuation_20261229/dominance_selector_20270101/：

| 文件 | bytes | SHA256 |
|---|---:|---|
| dominance.py | 4778 | bbb3a92029828b0d66eb89b81884faa123907bde06123cc455031481b5256e67 |
| evaluation.py | 8946 | 8afeeec9ff99613e343b38b8462f0f86c763318e79daa8f44f59d57b9f16678e |

完整理论、实际原 bank 身份和原 catalog 路径见 [CATALOG_DOMINANCE_AND_BUDGET_ZH.md](CATALOG_DOMINANCE_AND_BUDGET_ZH.md)。本次未运行神经模型、数值求逆、native backend 或重新采集数据。

## 1. 逐原子 margin 正确

dominant_plan 对实际原终端整数 ticks 做逐原子差，再取最小值 δ；没有先用未量化目标比较再漏掉 floor 误差。其

\[
m=\delta/(33/32)^8-\sum_{k=0}^7(c'_k-c_k)_+
\]

与理论比较引理一致。它保留所有八槽，逐槽计算正费用增量，故不会用总费用差错误代替早晚费用时序。

PROFILE 从原 binary64 精确提升为 Fraction。检查给出 rho>lambda、beta M≤1 及 H 的导数上界≤33/32；在原负值盒内，H 逆非扩张且常数收益至少保留 32/33。变量 INVERSE_SLOPE_UPPER 实际存的是用于逆下界的 H 斜率上界，不是 H 逆导数上界；当前公式使用正确。

image 与 video 的类型、范围、配对维度、image_point 的均值定义、self-exclusion 及 cell 绑定均有检查。最大可行 image 前缀是证明提出的候选，随后还对所有剩余可行计划直接验证严格 margin。没有求出未选计划的 NDU，也没有伪造其值。

## 2. 盒不变性正确，但范围是当前原模型

原求值只在末槽做一次有非零方差的 backup，之后都是 singleton。Popoviciu 给 Var≤M²/4，且 sqrt(1+x)−1≤x/2；因此一次风险惩罚≤beta M²/8。又 H(u)≤u（u≤0、rho>lambda≥0），故 H⁻¹(a)≥a。

代码的 lower_domain=min(g)−beta M²/8−sum(c) 是所有生成中间值与逆输入的保守下界。原终端在 [−1,0]，原累计费很小，因而该界严格高于 −4；所有逆像存在并留在盒内。比较证明中的逐槽最大费用亦满足原最大 stage fee≤1/32，保持相同盒。共同 setup 的 1,302,547/S 也远在许可余量内，实际 inverse 继续检查 bracket。

这个推导不能泛化到每层都揭示新风险的任意模型：那里不能只扣一次 beta M²/8。当前固定 terminal-only 目录满足其前提。

## 3. 九根与费用正确

原 fixed_value 恰好八根，之后共同 setup 一根。每根固定 2 次 bracket、280 次 bisection、1 次最终 residual，故完成后 9 根、2,547 residual evaluations。

固定费用保持 1,000,000 predictor ticks，三次 owner setup/decision 操作保持 300,000；新支持/支配代数明确由 fixed base 覆盖。成功评价的 setup 为 1,302,547 ticks。可行目录 N 项的原对照应是 8N+1 根，而非一律 81。N=1 没有节省。

精确净值界 delta_c/(1+rho) 至 delta_c/(1+rho−lambda) 与同一个共同 outer H⁻¹ 的均值定理一致。host time/storage 另报，未将根减少宣称为硬件提速。任何全目录或 110 位残差对照须作为真实额外工作单列，不能隐含在九根计数中。

## 4. 已修复的响应校验缺口

初次静审指出，原 validate_evaluation 只核 setup cost 和自洽 objective digest，没有重建完整 profile/prices/source；也未核完整派生数值摘要。上表绑定的版本已经修复：

- 完整预期 objective、source、profile、prices 和 cost rule 逐项相等；
- 精确改善上下界、maximum residual、tolerance、非 interval 声明与能力声明重建验证；
- 原八槽和 setup 的九个 argument 与实际终值、原费用及前一根值连接；
- 这些 linkage 检查只做 mean/variance/fee 代数，不另调用 H residual；
- response 明确 owner_commit_eligible=false、original_owner_run_mutated=false、production_adoption=false，未沿用旧可执行 paid response。

根 argument 链正确不等于独立验证了每个非线性根。模块的 residual 来自原 Decimal reference；另行 post-seal 高精度检查仍有独立价值，但不构成 directed-rounding interval proof。

## 5. 运行资格边界

evaluate 接收的是已审 paid/law 和 raw-bank 身份，不自行读取或验证原件字节；外围 driver 仍须用严格原 bank/parser 构造这些输入。本记录未将接口参数本身当成原件验证。

cell 1 仅一条 train capture，自排除后必须 unsupported，不能把 21 个 train query 写成全部支持。预算不足只能选空计划时仍需合法非空 law，不得跳过 self-exclusion。实际 owner 集成须另创建新的 objective/version/response 合同；当前离线结果不得提交至旧 R4 owner。

