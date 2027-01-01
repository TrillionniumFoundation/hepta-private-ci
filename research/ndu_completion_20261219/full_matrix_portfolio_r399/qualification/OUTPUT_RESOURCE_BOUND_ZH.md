# 固定133完整输出与资源上界
状态：SOURCE_ONLY。这里证明固定菜单的序列化容量，未运行候选、参考、isqrt、owner、AST或import。所有数值门、8MiB RESULT门和原物理限制不变。

## 1. 实际serializer与树计数口径
绑定root exact owner 13392B/0b68038dcb91cff4cf1e0fe751e729f4d9387e04dd486c1a54c843d61ac923a7。RESULT使用sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False，末尾一个LF；Fraction编为numerator_hex/denominator_hex，未用十进制浮点或repr替代。
一个tree node指JSON的一个值（容器也算一个），字典键及冒号/逗号记入对应值预算。引用在JSON中重复出现就重复计；prepared_result、返回、reference/check evidence、N32.rows的重复全部计入。不把Work的7634次运算虚构成7634份完整日志：原代码只留当前operation与逐原子/累计前缀，原字未删。
固定正常输入的Fraction（包括sqrt17外包和N32 selection）分子/分母均不超过72bits：普通dyadic/小分母数据直接满足；根参考scale2^64，sqrt17后除80至多71bits，w*外包分母至多67bits。正常候选p32根整数的平方乘积及独立sqrt17的133bit整数均可纳入128字节单值预算。正常字典键≤40ASCII字节，字段/状态/标签/错误固定串也落在该预算。≤72bit Fraction的wire≤82B，附≤40B键和标点≤126B；普通node统一取128B。
N22的256bit Fraction wire可达174B，N30的129bit输入及失败operand字符串另外保留。它们不借用72bit断言；为这些例外和固定失败前缀额外预留128KiB。511/257bit不合法结果不会被冒充已接纳Fraction；原journal的maximum_fraction_bits和当前operands仍完整保存。
此界覆盖正常固定输出和本菜单已记录的有限数值拒绝前缀。任意环境损坏、非预期无限长异常、OOM或硬杀不能据此承诺完整结果可写；原owner以完整序列化实长/写入/fsync/退出为准，超帽或保全失败必须失败，不删字段取得PASS。

## 2. 逐结构上界
设d为维数，N为原子数，K=d(d+1)/2。完成态JSON树中FullAtom有d+6个node，FullMoments有11+3d+K，Evaluation有6，RiskInterval有13，DifferenceBound有9。
逐源码字段计数（包括raw inputs、journal、prepared_result和result）给正常公共调用：
- reduce：114+14d+4K+N(21+3d)；
- evaluate：97+8d+2K；
- risk：77；
- difference：177+15d+5K。
固定菜单使四类总计5143、5540、3311、699，即14693nodes；向上取15000。F10.reduce单条3250，已包含64×8输入、两套支持检查、全部原子admission/witness、累加数组与矩验证，不按常见d2估计。
逐原子独立参考对应：
- reduce reference：23+6d+d²+K+N(11+2d)；
- evaluation reference：17+d+N(d+11)；
- risk reference：29；
- sqrt17 independent reference向上取32。
固定11/46/43/1参考据此≤7001nodes，向上取7200。reduce reference特意保存完整有序d×d矩阵，不当作上三角计。
检查记录单列：102个正常调用的三项通用检查2754nodes；reduce参考检查700；evaluate参考检查1518；risk见证/端点/精确风险检查4175；合计9147。家族附加检查取512，最终检查取128；整体向上取10000。require的evidence是当时完整plain快照；risk见证和sqrt17记录重复已计入。
31拒绝的call record每条≤512nodes。最大N11：65个原始d1 atom全部保存、admission未开始，树为511nodes；其余拒绝到达的d≤2前缀更小，N22没有d8。31×512=15872。拒绝通用检查713，加逐例前缀检查≤1024、菜单和31planned_refusals，向上取2000。
N32额外33重复行、selection、report计数和布尔状态合计向上取1024。失败时current_atom/current_term/current reference可能为小dict而非None；向上余量和附加保留额覆盖它们，不隐藏当前行。

| 部分 | node上限 |
|---|---:|
| 102正常公共调用完整记录 | 15000 |
| 101独立参考完整记录 | 7200 |
| 正常、家族与最终检查 | 10000 |
| 31拒绝公共调用完整记录 | 15872 |
| 拒绝检查、菜单与预声明 | 2000 |
| N32重复行与report其余元数据 | 1024 |
| 合计 | 51096 |
| 使用的整取上限 | 51200 |

## 3. owner包装与8MiB接合
普通树51200×128=6,553,600B；大有理输入和固定异常前缀另128KiB；owner包装另512KiB；总计7,208,960B，严格小于8,388,608B，剩1,179,648B。
512KiB包装针对本次冻结环境：freeze≤65536B、files≤24、三份before/use/after的完整名称总长各受同一freeze约束；每条pin只含bytes和64字节SHA，不嵌源全文。固定解释器的路径与版本字符串各≤4096B，environment只含单CPU、nice和5个rlimit；正常/固定拒绝没有IO异常。即使附加至多24个8192B有界owner错误描述，框架仍可由该余量容纳。此处是固定环境的容量合同，不对任意被替换的解释器字符串给无条件保证；解释器与freeze必须通过原owner准入，完整实际实长门独立保留。
该预算含RESULT本体和owner包装。START、launcher双流、outer回执分别走原生命周期帽；8MiB RESULT不是所有产物总量，也不能将RLIMIT_FSIZE64MiB解释为RESULT允许扩大。

## 4. 运算、内存与时间
单Work原256bit/8192op门不动。固定最大的完成Work为F10.reduce=7634；evaluate=320、risk=13、difference=464。N22/N30拒绝511/257bits算后结果，不宣称没有临时大整数。
有限菜单无递归扩样：133公共调用、101参考、43候选平方根、1独立平方根；多项式参考只遍历给定最多64原子、d≤8及N32的33点。参考不由候选Work计数控制，其循环边界由固定源码单列。owner CPU10/15s、AS256MiB、单CPU nice≥15、alarm30s、launcher45s+原清理窗、磁盘空闲256MiB均为资源上限/准入条件，不是完成时间或RSS保证。
完整报告和plain副本的内存峰值、Python对象开销、精确整数临时分配仍由AS门约束。输出7,208,960B上界不能倒推总RSS；资源失败必须保实际首次前缀和退出结果，不重跑同一owner或删例。

## 5. 历史与source状态
V1草稿e938b0ad26b03be4c1d0a74f09680604951105c0在F10的check调用开头缺行，根静态发现；从未执行。V2只恢复call head，并将两处certified_gap键名改为optimization_gap_upper_bound；没有改133/102/31、101参考、输入、异常门、数值公式或三依赖。完整旧稿和薄差分随包保留。
