# Indexed moving-price / first-passage oracle：执行前协议

## 1. 问题、合同与非目标

这项 CPU 资格检查只核验已写出的指数化 He–Xiong 子族：A(t)=exp(c t)，所有存续债券与新债的每笔 coupon 和 maturity principal 均按 absolute calendar time 指数化；按当前 indexed notional 等份回收 αV/m；资产 payout δV、税盾、到期偿付和新发行价值全量保留；没有另加重复计算的现金 cP。

该合同以 r_eff=r−c、q_eff=r+premium−c 精确约化到原固定参数模板，B(t)=exp(c t)b_eff。它是不同于原固定名义现金流合同的特殊子族。c 在 perpetual equity 的整个未来固定。本协议不把任意输入驱动 B(t)、非线性 drift、有限 reflecting wall、完整 network 或自适应 future policy 说成闭式可解。

完整数学合同见 INDEXED_MOVING_BOUNDARY_EXACT_SUBCASE_v2.md，Git blob 0920b99e54c54c3e8dd664a9a738abc0b039b982，SHA256 6ce3439747b57e09f1683980c0e792fbe49a2d077d0e7922de35613516932435。首次 active event 前没有 refractory；该附录的 renewal 公式用 k=0..floor(T/h)，零 horizon 项约定 F(z,0)=0(z>0)。本轮不另做完整 renewal-count 实验。

本轮没有训练、优化、数据集、随机路径样本或 GPU；不是新下游任务准确率、训练速度、全模态规模证据，也不宣称此合同具有文献首创性。

## 2. 输入身份与盲态封存

原 reference 是 he_xiong_reference.py，8,738 B，SHA256 0a82fa1bd8bd8802a5c351a9b8a2e3223b3a7ca9d50acd8f12cbd1ce9141b78d。它保持原字节，不修改。其来源为仓库已恢复 hx_reset_bridge/native_source/theory/he_xiong_reference.py。

执行前创建 FROZEN.json，绑定本协议、oracle.py 和上述 reference 的 SHA256、bytes 与 Git blob identity，并记录 UTC。oracle 先核验实际字节及硬编码的 reference SHA，失败时拒绝科学计算。冻结协议/源码的 immutable Git blobs 先交 parent；结果读取前不调整 fixtures、比较方法或通过门。

本协议编写和冻结前没有运行这个 oracle、预跑这些新 grid、检查新结果或调门。此前原模型审计与已发表结果并未隐藏；这里的预注册只对本次新增 fixtures 与检查有效。后续若发现错误，保留初版及失败，再建独立修订，不能覆盖记录。

## 3. 预先固定参数、网格与完整性

名义参数：r=.08、δ=.02、σ=.23、premium=.01、m=1、tax=.27、recovery=.60、aggregate annual coupon=6.39、aggregate principal=61.68。每个 c 重建原 RolloverCell，全部最优边界与价格模板重新计算。

- c = [−.01, 0, .02, .03355, .05]；包含 relative log drift 接近零的点。
- calendar t = [.2, .9, 1.7]。
- initial relative margin x = [.08, .3, .7]。
- remaining maturity τ = [.15, .45, .85]。
- first-passage horizon T = [.25, 1, 2]。
- PDE 有限差分步长倍率 [1,.5]。

完整归档必须包含 5 个参数域、45 个现金流积分、270 个债价 PDE、90 个股价 PDE、15 个边界条件、45 个首达/导数、3 个 c=0 一致性 rows。所有科学 rows 和各项现金流/残差/导数均写入 result.json；不只保存 aggregate pass。

## 4. 独立现金流积分与有限期限债价

生产 closed price 使用原 reference 的 passage/discounted-passage，按任意 τ 的解析债价构造。独立比较不调用原 passage：用 scipy.stats.invgauss 的 CDF/PDF。

若 relative drift μ<0，IG 的 SciPy shape=σ²/(|μ|x)，scale=x²/σ²。若 μ>0，取同 |μ| 的 toward-drift IG law，整体乘 exp(−2μx/σ²)，保留 defective probability。若 |μ|≤1e−12，使用 scale=x²/σ² 的 scipy.stats.levy，并在 row 中标明这是预先声明的零漂移数值分支；本 grid 的理论零漂移点仅有 binary64 舍入差。

按真实现金流分别积分 discounted coupon survival、maturity principal survival 和 discounted default recovery。scipy.integrate.quad 的 epsabs=epsrel=1e−10、limit=200；保存两积分的误差估计和 warning。每 row 的 |closed−integral|/max(1,|closed|,|integral|)≤1e−8；两 quad 误差估计各≤1e−8，且无 warning。误差估计不是严格数学上界。

## 5. 完整 calendar / tenor PDE 与边界条件

物理 debt PDE：
d_t−d_τ+(r−δ)Vd_V+σ²V²d_VV/2−(r+premium)d+(C₀/m)exp(c t)=0。

物理 equity PDE：
E_t+(r−δ)VE_V+σ²V²E_VV/2−rE+δV−(1−tax)C₀exp(c t)+d(t,V,m)−(P₀/m)exp(c t)=0。

每个 V=exp(c t)b_eff exp(x) 处，使用封存闭式价格的独立有限差分；不能用待检 PDE 反解二阶导再验证自身。calendar dt 和 remaining tenor τ 的导数分别计算，不能丢 −d_τ 或混为同一项。4 阶中心一阶/二阶 stencil，基准 h_t=1e−3、h_V=2e−4 V、h_τ=2e−4，同时按两步长倍率取值。所有 row 保存每项、残差、normalized residual=|sum terms|/(1+sum|terms|)，两步长均须≤2e−5。该有限网格数值门不替代全域解析证明或严格连续误差界。

边界值必须满足 equity=0、债价=αB(t)/m；τ=0、严格 V>B(t) 时债价为 exp(c t)P₀/m。默认与到期恰好相遇的 corner 不在本门内，避免给不相容 corner 值强作双重要求。边界与 terminal price 的 normalized gap≤1e−12。

equity right derivative 从边界向 continuation 区域五点单侧 4 阶 stencil 计算，两 h_V=1e−4 B(t) 和一半都须绝对值≤1e−6。仅调用原 x≤0 的零值分支不算 smooth-pasting 验证。

## 6. 首达概率、fixed-margin 偏导与 fixed-V₀ 总导数

本节首达与导数 fixtures 的初始 calendar time 为 0，与价格的三个 calendar 网格分开定义。在无上反射、constant physical log drift ν=r−δ−σ²/2 下，μ=ν−c。解析 F_c(x,T) 与独立 IG/Levy CDF 的绝对差≤1e−10，与原 reference.passage 差≤1e−12。

固定 x 的解析偏导为 (2x/σ²)exp(−2μx/σ²)Φ((−x+μT)/(σsqrt(T)))。与 c 的中心差分 h=1e−5 比较，绝对误差≤1e−7+1e−6|解析导数|；正值且≤sqrt(T)/(2σ)+1e−10。这个 score 上界只用于 fixed-margin 偏导。

每 row 另外固定 V₀=b_eff(c)exp(x)，仅在求导时固定这个 V₀，随后重建 c±h 的最优边界。链式总导数为 fixed-margin 偏导−[b_eff'(c)/b_eff(c)]F_x。b_eff' 用原闭式边界的 4 阶五点中心差分 h=2e−5；完整 fixed-V₀ 概率用独立中心差分 h=1e−5。两者差≤1e−5+1e−5|chain total|。每 row 保存边界导数、margin 导数、边界水平项、总导数与偏导，不能把 fixed-margin 偏导当作总导数，也不对总导数套上述 score 界或预设符号。

这一项核验链式求导 bookkeeping 与闭式价格模板数值，不是 b_eff'(c) 的新解析公式；两边都依赖已冻结的原 boundary 函数。若微扰使 V₀ 落入 stopping 区域，作为真实失败保留，不临时减小步长。

## 7. 负对照和 c=0

保留四个明确错误/遗漏的计算作为负对照：

1. 在正确物理债价中省掉 calendar d_t。
2. 在正确物理股价中省掉 calendar E_t。
3. 首达相对漂移中忽略边界速度 c。
4. fixed-V₀ 求导中忽略 b_eff(c) 的水平变化。

各负对照在预定网格至少一个点产生 >1e−6 的相应 normalized residual / 概率差 / 导数差，才证明该对照不是数值上空泛的。它们没有被拟合，也不与真正候选相混淆。

c=0 在三个 margin 的股价与 full-maturity 债价须恢复原模板，normalized difference≤1e−12；此项只是一致性检查，不标作独立新模型证据。

## 8. 执行、失败与报告范围

CLI：python3 oracle.py --reference 原文件路径 --seal FROZEN.json --output result.json。指定现有 ROG CPU，单线程，wall-time 上限 180 s，由 cloud 执行一次首轮；进程启动前由外层设 OMP_NUM_THREADS=1、OPENBLAS_NUM_THREADS=1、MKL_NUM_THREADS=1、NUMEXPR_NUM_THREADS=1，并由外层落实 180 s timeout。若超时，保留真实日志/已有原件，不能称完整网格通过；不自动加时、重投或更改协议。仅 CPU；不安装新包、不提交新训练任务、不修改任何 reference 或仓库分支。依赖 Python、NumPy、SciPy；版本写入结果。计算耗时截至 JSON 序列化前，仅描述此资格检查，不用于训练速度宣传。

任何 gate fail、完整网格缺失、unexpected exception、积分 warning 或输入 SHA 不符均保留并退出非零；异常写入原 traceback。若出现非有限数值，以 null 及原路径/数值 repr 单独归档并判失败，不能因 JSON 序列化丢掉失败记录。开始科学计算前拒绝已有 output 路径，落盘使用 exclusive create，不能覆盖首份结果。禁止看到结果后改门、删点或把新版本称首轮。本协议没有额外泛化、全参数域、完整金融最优策略数值验算或任意网络训练结论。

分布参数化核对：[SciPy invgauss 官方说明](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.invgauss.html) 与 [SciPy levy 官方说明](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.levy.html)。本地运行的实际版本另行记录，不把当前在线文档版本当实际运行版本。

来源：[He–Xiong 2012 author PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf)，[Journal of Finance DOI](https://doi.org/10.1111/j.1540-6261.2012.01721.x)。这些正式来源支持原债务滚动模型；本实验核验的是本任务显式定义的 indexed 子族及其推导。
