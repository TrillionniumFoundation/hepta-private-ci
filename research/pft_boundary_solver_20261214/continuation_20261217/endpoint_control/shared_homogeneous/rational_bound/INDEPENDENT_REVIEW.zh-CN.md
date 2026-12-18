# 有理数共享控制后验验证器：独立审阅与精确级数 oracle

结论：最终源码独立静态审阅无新增数学阻断；独立编写并首次实际执行的 7 项验证全部通过，0 failures、0 errors、0 skipped。误差界判定使用精确 Fraction，不把浮点 log 的值当作真值。

## 冻结文件

仓库 TrillionniumFoundation/hepta-private-ci：

| 文件 | Git blob |
|---|---|
| shared_control_rational_bound.py | bf6959ea1ef6efbb5073ca078efe2151ad30f898 |
| 原精确矩参考 | a4459b4f3486a35af1c57f0d6e6c1396a4a5d1c3 |
| log1p_rational_oracle.py | e3587aa64e5a1ab9f36d136bb61681bb51171b06 |
| independent_post_oracles.py | 2b4c101358f35e6dba8ce072c8164c1e2263b4e7 |
| POST_INDEPENDENT_RECEIPT.attempt1.json | e41f678031c92966f0252df82bbb562b1b73ba30 |
| SOURCE_FREEZE.json | 2e916c10211ac8f831151782d4ff1917cae1f34b |

隔离目录 /tmp/pft_rational_post_oracles_20261217/ 。Python 3.12.16、Linux x86_64。测试本体 0.02537784800006193 秒；这是该组小例的资格耗时，不是性能比较。所有执行源在前后摘要完全一致。未改根代理源文件或 refs。

## 数学与源码

源先执行 S/B/e 可达性判据，再精确检查 P²=P=Pᵀ、D=DP、局部 D 范数、raw/projected 两个候选的范数球和右支撑。P8 次序为 exp(N-Nᵀ)exp(Nᵀ)，expm1 的代数表达保持精确有理运算。

projected 参数界使用 ||R8|| 上包络加 sqrt(r)·2^-54，再除以 1-585/1984。raw 界增加投影距离；因两个候选都通过同一范数球，9/(8T) 全场界、(1+q) 全流界和 1/(32T) 能量界均适用。原行端点界正确使用 tr(R8 S R8ᵀ) 和 2^-54 sqrt(tr S)。

requested accuracy 与 valid bound 分开；较差候选可以得到有效但较宽的界。identity 分支使用精确零最优场。原先“未使用 P8 却报告零尾差”的语义已修复：projected 非零时该项为 None，projected=0 时才报0。

最终增量还绑定了完整 dimension/sample_count/coordinate_contract/S/B/e 快照：规范 Fraction 字串进入排序紧凑 JSON，再计算 UTF-8 SHA256。摘要帮助复核计算对象，不认证样本来源。维数≤8只限制矩阵规模，文案已明确任意 Fraction 字长仍影响运行成本。

sqrt_upper 的整数算法正确：对 a·2^(2k)//b 取 isqrt，再用精确不等式决定是否进一；没有假定 dyadic 上包络必等于非 dyadic 平方根。

## 与 P8 不同的独立 oracle

独立 oracle 使用 24 项标量级数。正 delta 的 log(1+delta) 在相邻交错部分和之间；负 delta 写 a=-delta，负级数余项绝对值不超过 a^(m+1)/((m+1)(1-a))。exp 的正项级数用下一项乘几何尾界，负参数用交错部分和。端点均为 Fraction。

另外实际验证 exp_upper(log_lower)≤1+delta≤exp_lower(log_upper)，所以五个对数区间通过了另一种级数的全有理交叉检查。math.log1p 只提出一个待验 binary64 候选，随后 Fraction.from_float 保留其精确值。所有误差界通过/拒绝都针对独立有理区间，不依赖 libm 精度。

## 实际覆盖

**平方根：** 27 组精确不等式，包含零、平方、非平方、极小数、逼近平方两侧；精度位数16/64/160。验证上包络平方≥输入，而且减一个 dyadic 格后不再是上包络。

**五个标量端点：** delta=-7/320,-1/100,0,1/100,7/320，T=7/10。非零情形核对参数、全场、最优能量区间和原行端点误差；identity 精确零单独处理。所有请求1e-12参数精度均通过。log区间宽度约4e-52至1.3e-43，所有判定仍为有理数运算。

**非坐标 rank-one：** v=(1,2,3)，目标1.01v，P=vvᵀ/14。raw=qI3，q是log1p(0.01)的存储binary64值；投影精确为qP。独立最优场初值是log(1.01)P，因此 projected 误差用标量区间验证；raw 真误差平方为 2q²+(q-log(1.01))²。实测 projected_accuracy_accepted=True、raw_accuracy_accepted=False。精确报告投影距离平方2q²，没有把投影后的好证书偷换给原矩阵。行端点还按||v||²=14独立验证。

**有效但不够精确：** delta=0.01、候选0，valid_error_bound=True，但两种请求精度都拒绝；独立log区间仍落在较宽有效界内。

**边界/拒绝：** identity非零候选、rank0、显式float转换、直接未转换float、bool/NaN、候选越球、端点越局部范围、维数9，均与接口一致。

7/7 是本套件的首次实际执行结果。根代理另有的初次失败和修订回执不被本结果覆盖或重写。

## 保留范围

此结果验证了不依赖数值 QR 正交性假设的后验误差计算，但仍以真实同坐标配对行及指定控制代价为条件。代码执行依赖正常软件/硬件语义，本工作不是 Lean/Coq 形式化认证。

证书绑定存储矩阵的精确实数解释及其连续 geodesic；实际 NumPy expm、Q24量化、HIA Cell合约和模型forward误差仍需另计。未执行LLM训练/推理、HIA/native、来源认证或去中心化性能比较，也未更新分支引用。
