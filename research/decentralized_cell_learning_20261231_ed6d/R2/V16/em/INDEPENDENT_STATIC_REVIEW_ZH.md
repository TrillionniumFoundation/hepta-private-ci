# HMM constrained EM candidate001：独立完整静态审阅

审阅对象为完整六件包 b5d4ac13ba5979c923b5788795e5255ed39753d6（48,567 B，SHA256 a3b36aa3476836e7596f622dc6023b1d7db21bf6a2c9c99ea5584fce4d09fb88），其中 em_baseline.py 为 f1807e4dc48919fe12cf7d4057a8611ef2ec9976 / 18,693 B / SHA256 b9f1199a36276f32d50b698aa92dc3fec5e88b1cdc80e1c829d16e1b3834b517。已完整阅读 405 行主源、THEORY、PROTOCOL、独立参考计划、README 与 manifest，并逐件复算 UTF-8 身份。没有执行 AST、导入、路径枚举、E/M 步、拟合、actor 或科学控制。

结论：在该固定两状态、正概率 box、同一训练观察和可信只写 sink 的研究合同下，未发现必须先修的数学或主流程静态阻断。下面是精确核对范围；它不替代独立参考或原 actor 的实际前置核验。

## 1. 前向与缩放后向

_forward 第66–94行：每个 episode 重置 alpha=(1/2,1/2)；首观察不走 transition，其余步骤先按对称 T 预测再乘当前 emission。scale 是该步条件观测概率，loss 累加 -log(scale)。正 box 保证理论上 scale 严格位于 (0,1)，非有限或非内部数值会真实拒绝，没有以 epsilon 替代。

expectation_stats 第143–155行：beta[-1]=(1,1)，从 L-2 向0回扫；使用 x[index+1]、beta[index+1] 与 scale[index+1]，分母索引正确。beta 是缩放消息而不是概率，代码只要求有限正数，没有错误地要求 beta<1。

第157–165行 gamma 用 alpha[index]×beta[index]，同时记录归一化前总和残差；第166–191行 xi 的四项按“前态行、后态列”排列：
(++),(+-),(-+),(--)。emission 和 next_beta 均对应后态。flip_terms 加第二、第三项，match_terms 按当前 observation 选择 gamma 正/负号。xi 行边际比当前 gamma，列边际比下一 gamma；未跨 episode 累积转移。

最后 F/C 与 NLL 是完整 episode 的加和。N_trans=总观察数−episode数；短序列长度1合法，T=0单独保留旧h。完整 fit 限定64×64，不会把任意短控制误记为完整训练。

## 2. M步、目标与量化

第230–249行：Q 分成 Bernoulli 翻转和匹配两项。对固定 E步统计，clip(F/T) 与 clip(C/O) 是该矩形 box 上的精确全局最大值；T=0时 Q 不依赖h，保留 previous_h 正确。手工 M 控制允许辅助计数边界，不声称所有这些极端计数都来自严格正模型的真实后验。

第314–325行的符号正确：q_gain=(Qnew−Qold)/O，nll_increase=Lnew−Lold，em_gap=−nll_increase−q_gain，对应精确 KL/O 非负。代码没有把容差诊断写成严格证明；容差内正 NLL 增量仍保存 floating_nll_increase_observed，超门保存原行后抛错，不放宽阈值。

第252–258行从实际 binary64 的 as_integer_ratio 做正数 nearest/half-up Q16，避免 float乘法再次舍入带来的半格歧义。最终连续点和编码点分别重算 NLL，保留编码退化，不选邻居、不按测试调参。

理论的量化反例成立：三条长度2观察 ++、--、+- 的联合似然为 (1+r)^2(1−r)/64，r=1/3时取1/54。p=7/8、h=11/54在箱内，h量化为13350/Q，使 r=87381/262144，严格偏离唯一最大点。因此连续EM单调性不能移交给最终编码。

## 3. 失败前缀与证据语义

第295–303行先调用 EM_FIT_INTENT sink，然后验证完整训练 shape；畸形输入不是已拟合候选。每轮 stats/proposal/目标诊断形成后，先 append history 并 emit EM_ROUND，再检查 passed 和接受 proposal（第341–345行）。因此最后一条 history 可能是已记录但未接受的失败轮；failure 明确另存 last_accepted_parameters，这一边界正确。

sink 本身是外层提供的可信能力，本模块只能要求“持久写或抛错”，不能在此证明磁盘落盘。若 sink 抛错，不返回候选，原 EMFitFailure 传完整可用前缀；hard kill 时只保证此前成功 sink 的记录，未返回的 E步中间消息没有虚构为已持久化。最终 result sink 若已写后抛错，外层必须以真实函数返回/终态判定失败，不能只见磁盘上的候选 schema 就采用。

输入 sequences、counts 与 payload 均为普通 Python 对象；当前实现不是对恶意可重入/可改写 sink 的隔离边界。未来 outer 必须冻结训练输入，sink 只保存不修改传入对象，并将真实返回、失败和原件身份绑定。这不是本固定研究原型的新增算法阻断，也不能把调用方信任扩大成生产权限。

## 4. 静态预算复核

32轮 E步，34次额外 NLL（每轮1次+连续终点1次+编码点1次），合计66次观察遍历。由固定 O4096/T4032，得到：

- validation 和 forward observations 各270,336；
- forward transitions266,112；
- backward transitions和xi rows各129,024；
- gamma rows131,072；
- M步32、Q评估64、参数量化2；
- 完整成功 sink1个intent+32个round+1个result=34。

此为源级语义预算，未运行；失败只记录真实前缀。fit内 timings排除最终sink的开销，外层仍须分别计入最终持久化、导入、原actor构造/编码/评估及退出成本。32轮EM和BP的32轮/最多12回溯不是同compute声明。

独立参考计划的13个 E案例，旧点路径项合计300、新点300，量化反例24，共624；短路径/镜像/多episode控制与四个人工M控制的角色分明。独立参考源码与outer尚未提供，不能先记通过。

## 5. 原 actor 与科学结论边界

此前窄核查的按hypothesis求和闭合，要求所有块真实共享 T/E、总初始sign prior=(1/2,1/2)、redraw规范化且保留sign质量。新源码实现两态简化本身，尚未证明实际12块F32数组满足这些条件；未来比较须沿原actor真实构造/读回/评估，不以两态数值成功替换它。

本审阅没有把无梯度EM写成无后向计算：scaled backward确实发生，也没有给非凸目标全局最优、严格浮点单调、同预算优于BP、真实用户收益或PoUW资格。旧不利panel保留；新seed/测试候选封存仍是未来独立执行协议。

审阅状态：FULL_SOURCE_STATIC_REVIEW_NO_BLOCKER_FOUND_WITH_DECLARED_SCOPE；0 AST/import/science/native/source modification。