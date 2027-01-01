# moment_fit / bp_baseline 001 独立源码审阅

固定原件：
moment_fit.py 3a6097a746aed628f45234d44e843d45f760e45f（7353 B）；
bp_baseline.py 218dfae76af0726c44ed4bddc216b44adc2161cc（7550 B）。
两文件已全文只读；0 AST、0 import、0 调用、0 新数据。原actor/权重另见8ba01a6a独审，根理论另见4cd5347独审。

结论：未发现这两个模块内必须修正的代数、循环边界或梯度错误。以下条件须由将来的唯一外层保留；本审阅不构成实际运行资格。

## 1. 矩与来源

validate_observations要求恰64个各64观察的episode，字段只能是id/observations、唯一非空id、严格int ±1。latent/test字段不能混入这个接口。

range(0,62,3)取0,3,…,60，共21块，读取到62，索引63是每episode未用于矩的尾观察。64×21=1344正确；两个乘积2688，central和四分片合计add调用2688。每episode固定归属index%4，一个块不跨片；24排列的加法与identity集合均对中心摘要核验，不伪称实际分布式网络。

这里只证明固定合成输入的字段/去重形状，不证明用户授权、时间因果或跨运营商来源。BlockAccumulator单独接口不验证真实独立性；条件仍是固定iid翻转/发射的三块定理。

## 2. 完全有理的置信半径

ε=1/12、δ=1/20，N=1344时x=Nε²/2=14/3。
代码累积k=0至12共13项，L=Σ x^k/k!≤exp(x)，因此双坐标失败概率4exp(−x)≤4/L；运行中用Fraction精确比较4/L≤δ，不依赖float log/exp/sqrt。

该比较在固定N上确实足够：仅k=0至6的和已经是45162928/524880，大于80=41990400/524880；13项和更大。故4/L<1/20。这里是源码对应的手算不等式，没有运行模块。

b区间截到[1/32,31/32]，与h∈[1/64,31/64]一致；r=a²区间截到[(1/32)²,(31/32)²]，与p箱一致。h反向单调映射和p端点保留符号sqrt正确。

重要统计范围：这个δ是每家族两坐标的同时失败上界。两个家族一起声称同时覆盖时，直接并集只给失败≤1/10；不能把本冻结δ写成整个双家族联合95%资格。不必改原半径/增加样本，只需按实际范围报告。

point候选可以在confidence状态UNKNOWN时仍存在；代码明确confidence不授予adoption。不能把RESEARCH_POINT_CANDIDATE升级成置信认证或收益保证。

## 3. 精确量化

rational_grid对非负有理数用商余数完成nearest ties-away。
emission_grid_from_squared_amplitude使用整数isqrt与平方阈值，和根理论精确p-Q16公式一致。先验箱点检查与编码后检查都保留，无静默clamp。
两个候选输出h_raw/p_raw应由后续同一个真实actor builder读回，而不是只验证理想参数。

## 4. 手写反向传播

loss_and_gradient的首步u=1/2，不做转移；之后u=h+(1−2h)q_previous。
每步f=(1−e)+(2e−1)u、q=e u/f与原绑参actor相同。
逆序grad_u/grad_e包括当前NLL和后续adjoint，p梯度乘观察符号，h梯度乘1−2previous；cursor0没有h项，最后无需传播到固定初态。每episode adjoint重置，最后loss与两梯度都按总token数除一次。

三固定梯度控制各为1次解析梯度+4次中心差分前向：静态总15次loss、3次gradient、105次forward observation、21次backward observation。容差5e−6是预定有限数值控制，不是对任意数据的梯度正确性证明。未来外层必须要求controls.passed后才使用BP结果，并保留全部失败。

## 5. 优化预算与初始化

INITIAL.h_raw=6882确实来自原四hazard整数raw的平均：0+1311+6554+19661=27526，除4得到6881.5，ties-away到6882。
原三p的raw为39322、49152、58982，均值49152。故tied-init和BP起点一致，位于固定箱内。

每轮只一次全batchgradient，至多12次投影回溯，最多32轮，最后1次loss。每次回溯使用实际位移g·(proposal−point)的Armijo式，正确；accepted才更新point，不按test挑最佳点。zero float step、回溯耗尽与32轮预算终止都原样记录，不等同全局收敛。

fit前验证开销、固定gradient_controls、最终编码及真实actor评价都应在外层总成本中计；模块fit计时仅包fit内部。counts会计入loss/gradient/validation/line-search，不能再把某些验证forward说成零成本。

## 6. 尚待接线

- 外层冻结具体episode生成与新seed，按完整episode分训练/确认；mirror不增加独立样本。
- direct与BP只接训练观察；true h/p/latent只能供生成与独立评价，不参与估计/选择。
- 共有builder把全部12块绑参，保留原prior/readout/regime_prior/reset，原constructor/dumps/loads/forward必须实际调用。
- 全部学习/量化/验证失败保留；无新seed替代或budget扩展。
- 只对本同族有限实验比较方法/成本；矩目标和NLL目标不同，不能写同目标最优性速度或全面BP替代。
