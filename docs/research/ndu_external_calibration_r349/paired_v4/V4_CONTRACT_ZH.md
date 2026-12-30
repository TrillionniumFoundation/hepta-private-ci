# V4 两后继精确矩形端点：SOURCE_ONLY 继任合同

严格父包：b05f65595f92a0b7b2971e62c78904dbf89b86c3，383415 B / ebc97ad00b1d8d8cf925502fad338ef280bbcc793ed6342841a148a2914afc3f。V4 论文包：78878085a24661b6a293b8324035ebff23936545，121078 B / ffc34476c5cf887594e112d0a7e4522982fa53d2816f5e0f3f80ec0eb6e5ffe4。

## 1. 唯一实现增量

只改变 paired_bounds.py：propagate 新尾段、三个必要纯有理 helper、标准库 isqrt 导入及准确文档串。Meter、inverse_slope、probability_box、analyze 和其余原函数原字不改。saved_inputs.py、reanalyze.py 和六件父 inputs 完整原字；不新增 IO owner、PRNG、科学模块导入或通用优化器。

原 weighted/extreme/交集、V3 normalized 权重与风险区间、原 checkpoint 和 dominance 全部先按原顺序完成。旧 dominance 内 returned_equals_normalized 只描述 V3 在本次输入上的返回，新增 V3_returned_interval 与 legacy_dominance_scope 明确它不是最终 V4 返回。其后才算新矩形端点。不得把保留下来的旧字段冒充 V3 历史实际输出的再次独立复核。

固定模型仍 h=1、β=1/4、值盒[−1,0]。未改 Saved 的 profile/protocol 双重绑定；inputs/source__calibration.py 的 PROFILE 与之逐字接合。分母 1+p(1−p)d² 使用原 h=1，绝不默许新的时长或概率在路径中变化。一般 K、variance-normalized 优化、对偶和跨批共同 law 改进本轮均不实现。

## 2. 数学门和实际舍入

令 dL=ranges[0].lo−ranges[1].hi，dU=ranges[0].hi−ranges[1].lo，R为原完整支持范围。检查 −R≤dL≤dU≤R、R≤1、βR≤1。ranges 由不变的 analyze 从两个 continuation 端点的可靠区间构造，覆盖完整线性路径；不能换样本极值。

真实权重 W(p,d)=p−βp(1−p)d/sqrt(1+p(1−p)d²)。P18 的单调性给矩形外界下端 W(pL,dU)、上端 W(pU,dL)，而固定p路径积分仍在其中。精确性只属于这个松弛矩形，不能称实际 NDU 可达集合精确识别。

每个非平凡端点令 x=n/d 为正有理数，1≤x≤5/4。固定 S=2^160，计算
q=floor(n*S²/d)，k=isqrt(q)，并精确验证
k²*d≤n*S²<(k+1)²*d。
于是 sqrt(x)∈[k/S,(k+1)/S]。保存原x、k/k+1十进制字符串、P160精度及两平方检查结果。没有 binary64 sqrt 或中点。这里是新增有理数后处理，非调用旧 NDU inverse/root。

d≥0与d<0分别选择除法分母端点，随后乘−βp(1−p)时交换端点。p=0/1、β=0或d=0直接给精确权重p，不执行额外isqrt。β=0分支是源码退化路径，未扩展当前固定β=1/4 profile。

保留两个角点的完整上下包围，取 raw_weight0_enclosure，再与 V3 权重区间及[0,1]相交。裸外向数值包络可能略宽；它的两项 dominance 只记录真假，不能作为必须通过条件。交集为空沿原 BoundInconsistency 保留失败，不删约束或重试。

仅用交后的非负归一化权重优化两个差区间端点，再调用原 inverse_slope，最后与原 V3 返回相交。新记录包括 raw、交后权重、风险、逆斜率、最终交集、10项必要逐端点支配及4项严格收紧标志。必要支配失败明确报 ArithmeticError；strict=false 合法，不用于改方法、半径或阈值。

## 3. 同一 Work 与固定资源

继承原 2,000,000 logical units、4096 retained-bit、45秒逻辑 deadline、55秒信号、60秒外层/CPU、512MiB、单文件4MiB、总输出16MiB。所有新增算术使用同一个 Meter，无新账户、免费第二阶段或预算提升。

新增计费是预付的固定逻辑上界，仍不是 CPU 指令或 Fraction/GCD/isqrt 内部步骤计数：

| 新子程序 | 每次预费 | 单次 propagate 最多 |
|---|---:|---:|
| 一次 Fraction add/sub/mul/div（含守卫） | 16 | 40 次 |
| 一个矩形端点的域/分支/记录工作 | 16 | 2 次 |
| 一次 P160 isqrt 和完整整数平方检查 | 32 | 2 次 |
| 投影检查、交集、极值及记录 | 64 | 1 次 |
| 原 inverse_slope 两次有理除法及检查 | 16 | 1 次 |

合计最多816新增units/propagate；四批沿不变 DAG 静态至多64次，故新增最多52224units、128次isqrt。这不是据实际V3调用数缩减菜单。零乘积、STOP和提前失败只减少实际次数；每个已开始步骤先收费，失败不回滚。零units的返回checkpoint用于时间/位数检查，不代表该返回之前的运算未收费。

新增 Fraction 运算在调用前以原分子分母位数给出其显式交叉乘积/加法的4096位保守上界；超过即失败。sqrt 的320位左移和两平方乘分母在执行前也检查保守4096位上界，再把全部显式整数送入原 Meter。inverse_slope前按最多3个新增bit保守检查。原 Meter 的口径不改：比较、归约/GCD等解释器内部不是逐机器指令/逐临时对象观测，不能把 max_retained_bits 当整个解释器的形式空间证明。

每次新记录不超过35个有理字段、4个至多约50位的根号word及固定结构；4096 retained-bit 门下，一个有理 wire 保守小于2560B。新增单记录保守预算104KiB、64次不超过6.5MiB。该估计不承诺父输出加新增记录必定通过原4MiB/16MiB门：原 Output 按实际序列化字节先核帽，超限保留首错及已写前缀，不拆分绕限或增加预算。

## 4. 菜单、数据与事件不变

仍是2 seeds×2 n的四批、全部6状态/3动作/两冻结critic和8根。原108 raw、158976 indices、全部500归档成员及原 mean/raw-second 约束均照旧。两个critic、全部政策、原校准区间、law/clock/费用、E0与δ=1/32不改。没有加入共同law跨批转移、真律新约束、终端 hull或新 critic。

真值原件只按不变 reanalyze 顺序，在四批新 BOUND 与 ALL_NEW_BOUNDS_FROZEN 完整保存后解析；原 true-negative、其他负下界和不确定项全部保留。新的方程仍是原E0上的确定性后果，没有新增集中事件。p区间[0,1]时，矩形权重仍可能是[0,1]，不承诺额外正接纳。

## 5. 失败与持久化

V3继承的 IO 首因/晚错、成员流与tar关闭、构造中途archive-after、source/config前后核、短写处理均原字。本次没有重新测试或修改它们。

一个 helper 中途失败时，其局部record未必已交给上层持久化；已预扣 Work 和原首错可由不变最终化路径保留。不得宣称局部中间值始终落盘，或严重FS/内存/进程截断后必能保存RESULT。BoundInconsistency可能保 workflow complete=true 但 bound_rows_complete=false；其余新算术/资源错误沿原首错停链。

全新输出目录 /tmp/ndu_r349_local_paired_actual_282018_v4，create-only。CONFIG只变数学source pin和输出目录；LOCAL_INVOCATION只变source/config/output路径及CONFIG pin。没有H请求；Root负责唯一实际入口。

## 6. 本包验证状态

仅做 JSON/AST/text/全文件pin及精确diff静态检查；不import候选，不调用 helper、propagate、analyze、sqrt数值菜单、科学或故障测试。原V3实际不重放。一般K仅附论文接口；没有primal下界替代。实际成功、根数量、收紧数量和耗时一律等待新入口真实结果，不由SOURCE_ONLY填入。
