# 连续视频 NDU V1 独立数学与源码审阅

状态：SOURCE_ONLY。完整阅读冻结理论与求解源码；本次未导入候选、未执行 AST、isqrt、求解器、像素提取、模型、训练或 H/CI，也未更新普通 Git ref。
V1 不应先运行；根已安排独立 V2 修复失败前缀与保存像素误差接线。本报告保留 V1 原文，不把 V2 未读差分算作接受。

## 1. 固定来源与范围

| 文件 | 字节 | SHA256 |
|---|---:|---|
| VIDEO_CONTINUOUS_NDU_THEORY_ZH.md | 8718 | 02b4abcca01a64557b6d7ba8639e894654afd6cc6440ebeb66b07d30b9606d51 |
| video_continuous_ndu.py | 9965 | 3d5bed7005bda3c117d3048a5499fa495e73bfbd17180c326d0e8f061e7f0e12 |

原路径为 /home/agent/ndu-r399-root-v13/ 下上述两件。包内保存完整原字节；后续工作盘是否仍有原路径，不影响此固定版本身份。
审阅包括理论全部七节、源码 checked 至 solve 的全部正文。没有审 companion reader、outer owner 或实际数据。
文中外部 Frank–Wolfe 引文不属于本次独立文献审阅；下列不等式直接由本文给定目标验证。

## 2. 数学结论：未发现确定反例

设 r=sqrt(1+Var(Y)/delta)。对固定有限概率空间，
DJ(Y)[h]=E h-beta Cov(Y,h)/r，
D²J(Y)[h,h]=-beta[Var(h)/r-Cov(Y,h)²/(delta r³)]。
Cauchy–Schwarz 使方括号至少为 Var(h)/r³，因此 beta>=0 时 J 对同一随机空间内的数值输出凹。
这与“独立随机选取某个输出 law”的混合不是同一种操作；本文件没有用随机路由替代数值融合。

每个像素的理想融合在 [0,1]，故本实例 Y_i(w)=-1/4-a_i w²-b_i w-c_i 共同落在 [-5/4,-1/4]。
Y_i''=-2a_i<=0；敏感系数 1-beta(Y_i-EY)/r >=1-beta D。
复合二阶导数的第一项非正，第二项不超过 -2(1-beta D)Ea。
所以 m=2(1-beta D)Ea 是有效的全域强凹常数；当前 beta=1/4、D=1，m=3Ea/2。
严格正 m 保证闭区间唯一最大点。Ea=0 的拒绝与此版本非退化合同一致。
这不证明网络参数空间强凹，也不需要把34个窗口错误假设成独立总体样本。

源码的全域支持检查也足够：a>=0、两个端点 MSE 位于[0,1]，由凸性给全域上界1；
内部顶点存在时再检查其非负，给全域下界0。a=0 时两端控制整条线性曲线。
因此不是只在有限已取点观察到支持后，就把强凹性推广到未取点。

## 3. 梯度、全域上界和停止

evaluate 在两个正根端点分别求 mu'-beta*cov/r，再取 min/max；cov 两种符号均被覆盖。
函数值使用 root_hi 得下界、root_lo 得上界，方向正确。

对 d=v-w>=0，最坏线性项是 g_hi*d；对 d<=0，则是 g_lo*d。
因此
- FW=max(0,-w*g_lo,(1-w)*g_hi)；
- 强凹上界在两个区间分别最大化 g*d-m*d²/2，使用 clip(g_hi/m,0,1-w) 与 clip(g_lo/m,-w,0)；
- 两个有效上界取 min 仍有效，逐点 upper+gap 是全局最优值上界。
各已取点 lower 的 max 与各全域上界的 min 正确合成全局区间。
selected 使用最佳已取点的 lower，所以 upper-selected.lower 为有效最优性差距上界。

严格正梯度区间才把最优点下界移至该点，严格负区间才移动上界；
区间包含零时不推断梯度精确等于零，也不强行排除一侧。
含零但全局 gap 仍过大返回 PRECISION_LIMITED；40个中点用完返回 BUDGET_LIMITED；
只有 gap<=2^-40 才是 TARGET_GAP_REACHED。返回的 bracket 是真实最优点所在区间，不是单凭网格分辨率得出的目标保证。
全程最多3个初始理想点+40个中点=43点，另1个保存交付值根，总44次根，低于48上限。
这里是源码计数，不是已执行的观测计数。

## 4. IEEE 全域界与 NDU 传递

对文中明确限定的 RN64(w)、RN64(F-C)、RN64(product)、RN64(C+product)、RN32 串行序列：
w64∈[0,1]、D64∈[-1,1]；差与权重舍入贡献至多2u64，乘法再贡献u64。
相加前距离理想 [0,1] 输出至多3u64，绝对值小于2，最后一次 RN64 再贡献至多u64；
RN32 贡献至多u32。故绝对像素偏差<=4u64+u32<2^-23，包含次正规数与数值零。
该论证没有使用零附近失效的纯相对误差假设。

理想像素与 target 都在[0,1]，于是平方误差偏差<=2*r_px+r_px²，精确均值仍满足同界。
全局扰动式 |Delta J|<=|E Delta|+beta sqrt(delta)||P Delta||2 给当前统一误差
E_round=(5/4)*(2*r_px+r_px²)。
于是交付目标即使不凹，任意理想权重的最优性差距仍不超过 ideal_gap+2E_round；
已有保存交付下界时，U_ideal+E_round-L_saved 也是有效比较上界。
这些是指定后端数学合同的结论，不能由一个保存权重的像素误差检查反推全部后端/全部权重已验证。

源码固定 delta=1 与理论实例相符；没有把此专用常数实现宣称为任意 delta 求解器。
4096位检查针对已检查/保留的约分有理数，不是所有临时大整数的全局内存保证。
输入任意512位分母并不保证一切后续值都通过4096位门；拒绝应保留前缀而不是扩大门。
本次未计算任何实际根或实际数据的 bit peak。

## 5. 两项具体 V1 接线/保留边界

### A. 异常前缀缺少调用者可取得的记录

solve(document) 的 budget、delivered、history 均为局部变量，只在正常末尾 encode 后返回。
初始 history 使用列表推导；中途 evaluate 或 checked 失败时，先前已经完成的数值结果也不会通过 API 返回。
所以正常 BUDGET_LIMITED/PRECISION_LIMITED 返回具备完整历史，不能据此声称异常路径同样完整。
若 outer 仅调用此入口，没有额外调用者 journal，就无法取得这些局部前缀；本审未读 outer，不声称所有外层补救都不存在。

最窄修订是调用者拥有的 fresh journal：每主要阶段、每根与每个已返回点先挂载，再执行依赖断言；
首错与保存失败的次错分开保留。不改变公式、点数、精度或原数据。根已安排 V2，待独立差分核对。

### B. 保存像素实际误差尚未被此消费者接入

V1 validate_rows 读取 a/b/c、delivered_mse、w0_ideal_mse，solve 的 delivery_contract 只返回理论 r_px。
它未读取 companion reader 的实际 max_abs_pixel_error，也未记录 pointwise_bound_holds。
理论已要求此固定 w0 接合，所以需要 V2 消费实际字段。此点态接合仍不能把 all_backend_equivalence_verified 改为 true。
本审不推测 reader 的未读字段格式；由其已审实际接口绑定。

## 6. 技术结论与尚未执行的事项

上述强凹性、梯度符号区间、全域差距、最优 bracket、停止分类及 IEEE/NDU 传递，未见确定数学阻断。
V1 的异常留存与实际误差接线是具体源码范围问题；它们不要求增加数值菜单。
根已明确不运行 V1。V2、具体输入/来源、outer 生命周期与完整结果保留需分别接合。
本报告不声称新最优权重、实际收益、后端一致性、净费用、总体泛化或任何生产激活。
