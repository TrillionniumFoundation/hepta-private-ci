# H36 I/S 完整固定续行的 P256 producer：方法 V1

状态：SOURCE_ONLY；作者未 AST/import/调用 solver/普通测试/模型/native/provider/写 Git refs。
本稿对应新的 h36_p256_fixed_family_v1；旧 I/S58、旧 H36 owner 和两套原数值源均不改。
生产入口只读；execution_permission 恒为 DENY_ALL。

## 1. 已有接缝与本次增量

原 causal_information_tree_v1 接受真正的 terminal Interval：
tree_contract e6fb6fab4cfea378d5284288e78b75dea019d343；
tree_solver ddcd7f372c5e8a67538e31d65bfdde720f3dc1f1。
两文件分别保持 horizon<=4、nodes<=127 等原门。
它不是 ScoreLeaf；本次没有伪造 report/leaf，也没有放宽任何原类型或盒域。

原 M4 interval_fixed 9342a2ba7e4b160cb9df1cb1219db237bdb73b94、
elementary 669b9c31dada89ce116612136a48e3f40387e729 原字节复用。
原 Work fa57917afabf1a8ff86353129f1279dd2fda0268 逐字放在新包 inherited_work.py。
这样复用同一具体 Work，而不导入整个旧 optimizer 的其他生产模块。

新模块增加完整路径冻结、图/原件身份检查、逐槽调用和新版本选择记录。
selection 只从 ddd65a84fcc4554f3c56da2bfa5c358bd2634467 做 schema/profile/M4 版本替换；
observer 从 afcc9df858c71718bcb7f2aa57d6f2a775bd83cd 改为严格原 OfflineContentController。
旧两个公共入口仍按旧 schema、旧类和旧 profile 拒绝新对象。

## 2. 冻结条件模型、时钟和费用

输入必须是 I/S58 的严格 OfflineContentController，且 controller.work 就是本次 Work。
新 source profile 为 hepta.h36-is-content-offline-replay.v1，phase=READY，真实 slot=s<36。
保留同一个 JointOwner、5 个 frontier/binding、原物理资源轴、余额、pending/ack 和所有过去记录。
本入口不创建/恢复/迁移 owner，不运行 setup、step、cleanup、close 或任何 decoder。

先验证完整 2478 状态、7844 service、2415 TAIL 的原图结构与合法 progress 轴。
每个节点的 terminal 必须等于原质量函数的整数 ticks；
每条 service/WAIT 的费用与后继必须逐项等于原 four_contract。
保留完整 graph TSV、完整 saved plan TSV、质量 JSON、目标 JSON、setup receipt、
过去同 owner 的所有 slot 记录与费用、前后 owner 观察和 source 读回。

旧 native 表只经原完整 decoder 重新解码后读取 choice 字段。
其 ACTION 是 optimal-child backup；任何 native 浮点值都不输入 P256 转换。
给每个当前合法首动作 a 冻结一个完整的成功续行：
第一个时隙执行 a，随后用该表的 choice；选 TAIL 后每个真实剩余时隙都执行 WAIT。
已经处于 TAIL 的状态使用当前 slot，而不是较早的 sum(progress)。
路径长度严格 n=36-s，不额外插入“TAIL 风险步”。

每个真实时隙的已知费用为 c_t=old.slot_fee(progress,action)/10^10。
终值为 G=-terminal_debit_ticks(final_progress,quality)/10^10。
原 cleanup/close 只在这个终值中计一次，不增加 NDU 时间步。
已花 setup 和过去 slot 费用保留为历史账，不再从当前 continuation 扣一次。
输出不是 setup 前的全路线价值。历史质量记录生产成本也没有免费重基准。
新增评分、读取、P256、编码等 host work 不在原四轴物理价格中；full_host_cost 仍未知。

## 3. 逐槽组合与原 NDU 一致

原参数逐字解释为 IEEE-754 有理数，delta=1，rho=.02，lambda=.005，beta=.1，M=4；
小数仅作显示，计算以原 PROFILE_WORDS 为准。h(u)=(1+rho)u+lambda log cosh(u)。
在 [-4,0] 上 h'(u)>=1+rho-lambda>1，故 g=h^{-1} 的 Lipschitz 常数
C=(1+rho-lambda)^{-1}<1。
对于唯一成功后继，真实条件方差为 0，真实风险函数为 F(v)=v。
该条件模型的一槽更新就是 V_t=g(V_{t+1}-c_t)。

rho=4lambda 且原 lambda>1/256，所以 4(rho-lambda)>3/64>1/32。
由 log cosh(4)<4，h(-4)<-4-4(rho-lambda)。
当 0<=c<=1/32 时，[-4-c,-c] 在 h([-4,0]) 内，因此 g(v-c) 保持 [-4,0]。
原 beta<1/8，故 beta*M<1，亦满足原有坐标单调性条件。

实现先核真实 terminal ticks 在 [-4,0] 和真实 fee ticks 在 [0,1/32]，
再做有向 rational 转换，且核完整转换区间。
这是必要的：原 tree validate 会与已知盒相交，不能让它掩盖原费用或终值越界。

从终值开始逆序执行：
Problem(horizon=1, root 唯一 action / Branch(child=1,p=1), child 真 terminal Interval)。
每个调用仍走原 validate、两次 _point_risk、完整 rhs 域门、inverse 和原 VALUE_BOX。
即使 p=1，原向外矩运算仍可能产生微小宽度；没有把它换成手写 g(v-c)。

归纳证明：终值转换包住精确 G。若 I_{t+1} 包住实际 continuation，
原一槽定理和坐标单调性保证输出 I_t 包住 g(V_{t+1}-c_t)。
有限归纳给出 I_s 包住同一条完整路径的价值；所有 n 个时隙和终值费用各出现一次。
这不扩大一次旧 solve 的 horizon，也不调用 horizon<=4 的 model_error_bound 来证明 36 层。

若另外有每槽共同域下的局部误差界 e_t，则同一固定路径满足
error_t <= C error_{t+1}+e_t，展开为 C^n error_36+sum C^j e。
本实现直接返回实际向外区间，没有把未测的 e_t 或计数猜成数值宽度。
P256 终值/费用有向舍入和原风险/求根误差已包含在返回的实际端点内，不能再重复加。

## 4. 有限 family 选择的条件保证

设合法首动作集合 A 完整非空；每个 a 的整条冻结续行为 pi_a。
新 producer 给出 L_a <= V(pi_a) <= U_a，并保留每条完整政策和全部数值原件。
选择 a_hat=argmax L_a（原顺序破同分），则
max_{a in A} V(pi_a)-V(pi_a_hat) <= max_a U_a-L_a_hat。
新 selection 输出的只是这个 conditional_frozen_family_gap。

这五条或更少的路径只是已声明 family，不包含所有 H36 未来反馈/replan 策略。
不能将 max U_a 称作全 H36 最优值，也不能把一次首动作称作完整 stationary policy。
新 Decision 不授予旧 owner 分派某个新动作的权限；旧 step 仍选择其原保存计划。
若要真正替换旧 step 的执行政策，需要另行审查 pending、历史审计和恢复语义。

原 I/S 连续内容终值到整数 ticks 的误差严格小于 1/10^10；
在相同路径、条件律、参数及全部费用下，收缩给出固定路径误差仍严格小于该值。
因此上述有效整数目标 family gap 加 2/10^10 是安全的连续质量目标转移界。
这只处理原一次终值舍入，不覆盖 setup 改价、host work、自然律差或模型变更。

## 5. 计数、失败与真实边界

旧 solve 无 counter reset。本入口也不重置 f/e/tree counters、参数或 Work 时钟。
每个真实调用紧前才计 solve_attempts；原 solve 局部返回后立即保存 Solution 和 solve_returns。
原调用输入、11 个累计 counter 的 before/after/delta 均保存。
包装保留原 Work.take/_before/_observe/check 顺序及原异常；
唯一扩充是保存 secondary 异常对象和 traceback，不仅保存类型名。
末次 check 失败时仍有局部输出或完整 provisional，returned 保持 False。

完整调用上界 A(36-s)<=180；180 不是 actual 计数。
原 inverse 的 200000 reservation 不减少；额外树层和新薄层另有明确项目，见容量合同。
没有 CPU、wall time 或真实物理费用为零的声称。
一次原 solve 内没有合作式 checkpoint；取消在该有界原调用前后检查，不能声称中途抢占。

源码 hash、记录 digest、相同标签只证明声明的身份关系，不能证明自然条件律覆盖、
actor 观测充分性、共同四模态语义、真实执行失败概率或历史数据来源。
本模型是固定参数、原观察重构输入、记录 I/S 输出、服务成功条件下的离线监督。
已生成输出的质量不是免费在线信息，PREPAID_ONLINE 不受支持。
公开历史 JSON 明示未含 private tensor/outbox 内容；缺少原件时不得免费重跑模型补齐。
当前新源码、7 普通方法和真实 producer 均未执行。
