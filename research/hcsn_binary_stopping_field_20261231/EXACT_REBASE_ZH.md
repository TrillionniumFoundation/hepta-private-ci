# 精确条件重基：数学提案与限定 CPU 资格

固定基线：85860ef707d89eec61b70dfad0b8ff2b19b3c572。新增 arbitrary_rebase.py 与 qualify_arbitrary_rebase.py；五份已发表依赖逐字节保留。这是数学提案，没有 owner 写入、签名、采用、原生代码或外部动作。

## 1. 条件未来等价

旧二元静态隐藏态模型的观察在隐藏态条件下 IID，准确率 p∈(1/2,1)、单位观察费用 c>0。令 λ=p/(1−p)，原先验赔率 O_0=b/(1−b)，原行净索引 k 对应 O_k=O_0λ^k。当前保存行是 k_*，取它的真实后验 b'=q_{k_*} 为新先验，令 j=k−k_*，则
\[
O'_j=\frac{b'}{1-b'}\lambda^j=O_{j+k_*}.
\]
后验、正符号概率、终止收益与费用相同，正／负符号仍令索引加／减 1。原精确停止问题的继续区间平移，最优条件未来 Q、V、期望观察数 T、成功率 S 及规范平局动作相同。b=0／1 单独处理，后验确定且规范立即停止。

新初始**轨道索引**是 0，保存数组的 initial_state 下标不必为 0。旧头为原初始状态额外保留的不可达行不一定出现在新头，不能把条件未来同构扩大为整张旧表迁移。

本次程序检查的 reachable 严格指 **Loaded head 允许的最优策略转移图**：只有 observe 行可消费符号，terminal 不再观察。它检查该图的全部循环、两符号边及终止边界。331 个行对／340 个边对不是所有“强制继续”策略的运行覆盖。更一般的条件未来分布关系来自 IID/Bayes 赔率恒等式，不来自这两个有限计数。

## 2. 接口与权限边界

propose_exact_rebase(old_payload, current_state, limits=None) 先完整加载并重新构造校验旧 canonical 头，再验证 current_state 为有效保存行。它取该行精确 posterior，保持 p/c，生成新 canonical 头，并核对全部可达 Q/V/T/S、posterior、观察概率、动作及 children 同构。返回两个 bytes：new_head 与 statement。

verify_exact_rebase(old_payload, current_state, new_payload, statement) 重新完整加载两头，重做关系检查并比较声明的完整 canonical 字节。声明绑定旧／新 artifact identity、旧／新 task_identity、原当前行、净索引和全部映射。它是可重核数据，不是 owner capability。

current_state 仅检查 artifact 内 membership，**没有证明真实 owner 正持有该状态**。原 task_identity 包含初始 b，因此重基一般改变它；即使身份相同，也不授权原 objective-class。声明明确 owner_currentness_verified=false、owner_migration_executed=false、objective_class_authorized=false，宿主不能用数学等价跳过原签名、目标、来源或当前性检查。

## 3. 费用、计数与绝对截止必须保留

k 是正符号数减负符号数，不是总观察次数。原 NET_INDEX_COUNTEREXAMPLE.json 实际通过合成“正、负”两次接口转移，回到同一净索引 0，却已支付 2c=1/32。未来价值仍是 V，包含这段过去费用的条件价值是 V−1/32；新先验不能抹去已付费用。

真实原 owner 必须保留累计观察数、已付成本、原绝对 deadline、source、epoch/fence 与原任务 lineage。提案没有接收或修改这些事实，也没有生成新时钟。T 是未来期望观察数，不是 elapsed wall time、外部 action clock 或绝对截止。改变 p、c、隐藏态动态或真实观察语义不属于本等价合同。

## 4. 唯一冻结执行的结果

协议 SHA-256：2dafb07553426a59c821c998840332f70bcc1cbda4a485d5da1d0d363013b66d。主面板固定 p∈{2/3,3/4}、b∈{1/3,1/2,2/3}、c∈{1/16,1/64}，逐每头全部保存行；另四个事前配置覆盖确定先验0/1、c=1/2与空继续区间。没有随机采样、训练或事后挑点。

| 项目 | 实际结果 |
| --- | ---: |
| 旧头配置／重基 cases | 16／121 |
| 检查 | 2,357 全部通过；process exit 0 |
| 可达状态对应／允许的符号边对应 | 331／340 |
| 新头保存后重新加载 | 121 |
| 独立稠密穷举调用／完整策略 | 21／672 |
| 实际 forward／observe 调用 | 662／682 |
| 终端观察拒绝／其他命名拒绝 | 161／20 |
| task identity 改变／相同 | 105／16 |
| 原输出文件／总字节 | 272／823,535 |

逐 case 从原文档独立遍历两图，以 Fraction 直接重建赔率关系，再调用实际 forward／observe。p=3/4、c=1/16 子面板另用不导入生产求解器的稠密全策略枚举，核每个新头全部 Q/V/T/S。生产声明验证不是唯一对照。

20 个其他拒绝涵盖五种无效 current、旧 Q 篡改、四种声明篡改、三种合法但 prior/p/c 不符的新头、六个构造预算、一个 rebased posterior 超过64位输入限制的情况。超过输入位宽时旧头仍可合法加载，提案必须拒绝，不能舍入。六个预算为状态数、绝对索引、定位步、策略求值、分数位数、有理API操作数。

显式 API 账目为 proposal 135尝试／122完成、verify 128／121、121次冷加载、16次旧头构造、17次显式旧头加载、5次负控头构造、21次参考调用。loader／proposal／verify 内部还会精确重构；这些显式计数不是全部 Fraction 操作或 bit complexity。

RESULT.json 为179,018字节，SHA-256 fab730d7082bf01f02ad1988edec32fca4388fb3267ca994f9c0f69274d300e9。模块入口至RESULT写入并读回5.395986409秒，截止于最终receipt／manifest／stdout之前；不是完整端到端或HIA性能。内部60秒、外部timeout 90秒、原件16 MiB为事前上限。没有为改写时间重跑。271条原manifest全部再核，唯一额外成员是manifest自身。

## 5. 文件、复核与未覆盖项

新增源码：[arbitrary_rebase.py](../../tools/hcsn/binary_stopping_field_20261231/arbitrary_rebase.py)、[qualify_arbitrary_rebase.py](../../tools/hcsn/binary_stopping_field_20261231/qualify_arbitrary_rebase.py)。协议、完整结果、执行终态和原件归档位于 [rebase_qualification](rebase_qualification/)。原 N+1 独立静审见 [STATIC_REVIEW_ZH.md](STATIC_REVIEW_ZH.md)；其0执行仅指该静审，不是本次新协议的执行状态。

在完整仓库根目录，指定尚不存在的输出目录：

~~~bash
timeout 90s python -B -m tools.hcsn.binary_stopping_field_20261231.qualify_arbitrary_rebase \
  --protocol research/hcsn_binary_stopping_field_20261231/rebase_qualification/PROTOCOL.json \
  --protocol-sha256 2dafb07553426a59c821c998840332f70bcc1cbda4a485d5da1d0d363013b66d \
  --output REBASE_LOCAL_CHECK
~~~

121个case不覆盖所有可准入参数。一般结论依赖上述代数、原停止定理与完整头校验。本次没有原 Cell journal 迁移、HIA／Rust native、自然任务收益、真实owner当前性、成本完整性或开放式RSI的新资格。
