# 下一增量的回归设计：cohort坐标与共同θ

状态：设计向量与必须满足的断言，尚未写入Rust测试模块，0执行。
本表不增加75b的27或492e的7 authored测试计数，也不重跑旧585/新201。
“解析期望”来自本包证明的符号代入，不是本轮计算日志。

## A. 第一增量可实际覆盖的固定unit路径

| ID | 输入/情形 | 必须保留的断言 |
|---|---|---|
| C01 | 原合法unit cohort，已有成功valuation | credit只读同episode私有primal；原value、source、计数、已发生费用不变 |
| C02 | 不等Done费、gross各异 | terminal/gross/cost系数按同一net位置；不能root事后扣费或重复扣fee |
| C03 | 一个Done组有多条hidden terminal行 | 每行系数λ_done A/count；公共program只有一个，不按hidden gross分policy |
| C04 | 多个完成age、Still边持续 | λ按age0→后续传播；每waiting tick logE只计一次，Done不重复套当前tick |
| C05 | post duration=0 | primalE=1，post terminal链仍成立；连续u偏导不得无依据置0 |
| C06 | 两个public Done key的program definition相同但fee或memberships不同 | 保留两组各自λ/后续值；不能仅按definition串成同一child |
| C07 | 原source行置换但保持原官方order绑定 | 不允许未经canonical重新冻结就错位接assessment/gradient；核原sample/evidence |
| C08 | 期望terminal/C0/各public c_b共享坐标 | gross=+τ，C0=−Στ，c_b=−Σgroupτ；不产生独立可调hidden fee |
| C09 | 未完成valuation、缺arithmetic、错误receipt source | 在数值反向前拒绝；原forward prefix仍可读 |
| C10 | 同output第二次调用、旧account失败或已unwound | 首错吸收；无新counter/重启；不把旧成功primal删除 |
| C11 | allocated-output/reference cap不足 | 分配和复制前同counter预费/拒绝；不能跨262144 cap |
| C12 | 最后一row数值返回后account checkpoint失败 | 完整输入/返回区间先保留；credit receipt不生成 |
| C13 | 在固定内部注入点panic并catch | in_flight/同account poison留下；之前完成与当前attempt数据不丢；无复开 |
| C14 | cotangent达到/超过原raw±2^48界 | 界内按原inclusive域；超界Err，不饱和；不得称midpoint完整梯度 |
| C15 | count/total不是Q32整倍数 | 直接精确整数比率向外缩放；不同于先round ProbabilityQ32再相乘 |
| C16 | Q32 terminal tick与Q38 exponent tick | 单位换算恰为1/Q32、1/2^38；不能混成Q24参数tick |

C13的panic只用于普通contract测试替身，不是模型调用或native异常资格。
第一增量应继续保留原numeric range/domain/profile；不引入真实law或actor参数更新。

## B. 数学/weighted后继必须覆盖，但不混入unit资格

| ID | 精确情形 | 解析期望或拒绝 |
|---|---|---|
| W01 | E=2，两个原子y=(-4,0)、p=(1/2,1/2) | J=−8/3；A=8/9；B=−8/9；terminal各4/9 |
| W02 | W01 raw w=(1,1) | dJ/dw=(-8/9,+8/9)；Σw_i dJ/dw_i=0，检normalizer/Euler |
| W03 | W01 p_bad=θ | θ=1/2时dJ/dθ=−32/9；仅terminal/clock求导给0是错误变体 |
| W04 | E=2、y=(-3,-1)、p各半；dp=(d,-d)、dy=(s,t)、du=v | 总方向导数=−16d/9+4(s+t)/9−8v/9；同θ三类项同次累加 |
| W05 | 同源raw质量与条件概率两种实现 | 证明(6)/(11)/(12)沿合法方向一致；不得重复dq与vdp |
| W06 | 只改变一个age质量而原row和上下游不变 | mass conservation不成立，方向拒绝 |
| W07 | 总质量0、条件质量0、分母超位数、负weight | 不构造0/0 posterior、不ridge、不变unit_count；前缀保留 |
| W08 | 同一public cell内两行fee变化方向不同 | 实际public partition邻域改变；不宣称固定树方向是原模型梯度 |
| W09 | 隐藏source Y=(-4,0)，E=2，同一公开history | 正确−8/3；错误先source flow后平均−2必须区分 |
| W10 | posterior prior各半、likelihood=(θ,1/2) | w0=θ/(θ+1/2)，w0′=(1/2)/(θ+1/2)^2；Σw′=0；漏分母拒绝 |
| W11 | 同一child在点上等值但邻域分别−2±θ | 各半值导数0；错误merge单child导数1，禁止仅点值合并 |
| W12 | m=−2、E=1纯局部helper | A=1、B=−1；u=0的合法单侧clock敏感度不为0 |

W01–W04/W09是声明的解析E=2层，不能冒作canonical P一tick或原真实service receipt。
加权primal和其reference若将来执行，须另冻结入口/有理位数/操作帽；本包不提供执行请求。

## C. 不得由普通pathwise或Z替代的边界设计

| ID | 精确情形 | 必须区别 |
|---|---|---|
| B01 | 隐藏U导致Dθ=1/2，固定terminal y、每ticke>1 | 原J′=F′_e(m)[y−F_e(y)]>0；pathwise D′=0 a.e.不闭合 |
| B02 | 公开U、aθ=1{U≤θ}、E1、terminal−1/−2 | J=−2+θ、J′=1；a.s. strict不保证可交换微分 |
| B03 | max(−2+θ,−2−θ)在0 | kink无唯一梯度；不能任选tie winner输出“完整梯度” |
| B04 | 有限全部reachable菜单有uniform局部strict gap | 只允许固定分支局部credit；不推出全θ/共享参数Bellman拼接 |
| B05 | Smooth transverse ODE/reset | 固定时刻X使用saltation式(17)；event-time X口径不能混用 |
| B06 | grazing、事件换序、Zeno或Brownian hitting | 明确不支持该ODE证明，不把失败denominator截正 |
| B07 | 独立非退化driver、确定yθ=−2+θ | Z=0而模型梯度1 |
| B08 | y=−2+ξ，ξ=±1，θ未参与 | Z=1而模型梯度0 |
| B09 | 同NDU改善方向，风险indicator跨阈值 | 物理risk单独验收；不得使用价值权重当risk probability |
| B10 | unit-only provider没有参数Jacobian | 返回scope缺失/未实现，不填identity Jacobian或零law梯度 |

这些是后续数学/实现设计的边界，不属于本轮已执行回归，也不改变之前通过或失败的任何原件。
