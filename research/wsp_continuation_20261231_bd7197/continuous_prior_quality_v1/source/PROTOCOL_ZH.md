# 连续 prior 与固定初始质量编辑：新种子质量实验

## 状态和问题

这是可复核源码包；尚未生成新观测、构造新模型、导入数值模块或执行科学。prepare.py 只做来源/环境哈希、compile 与原函数 AST 同一性核验；源码冻结不赋予科学执行权限。实际 SOURCE_FREEZE、独立源审及唯一 owner 仍需取得，root 是唯一科学派发者。

问题固定为：在两个已知 Markov 家族的新种子上，原连续均匀参数先验的 canonical posterior 能否改善原12点模型隐态 proper score；有多少差异可能来自初始先验质量，而非连续联合表示。结果只回答这64条新合成流，不自动获得十族门、原1536面板、NDU、Pocket交易收益或生产资格。

现成 continuous_count.py 完整原字复用。仓内已有765短流精确资格和count kernel证明，本轮不重复。连续64步是既有F64实现，保存全joint和逐时刻机械检查，**不宣称获得64步理想递推的统一精确误差证书**。

## 固定六个比较对象

1. continuous_uniform_prior：p∈[1/2,1]、h∈[0,1/2]独立均匀，p/h每流固定；四个Beta形状均1。
2. rho_1_128：原已冻结 NPZ，不改任何参数。
3. rho_0：原同schema零reset控制 NPZ，不改任何参数。
4. prior_edit：从rho0派生，仅改 prior(12,2) 的F32质量，最多24词。
5. last_observation：当前观察作为当前隐态的hard概率，前一观察作为下一观察预测；第一步forecast=1/2。
6. oracle：诊断用真p=4/5、h=1/8或1/4两态精确滤波器，具有普通actor没有的真参数信息。

主比较仍是每族连续prior减rho1/128的逐时刻隐态NLL，先镜像对平均，再16对平均。全部对象/指标同时保留；prior_edit减rho0是预声明次比较，不替换主比较。NLL用自然对数；Brier沿用单一正类坐标平方误差。last的0/1不平滑；真实事件概率为零时NLL=+∞，JSON用null与正的zero_probability_events共同表达，不能把null当0或丢弃该对象。

## 初始质量编辑的实际张量语义

原NPZ不存log_weights。原Belief存严格正F32 prior(12,2)，initial()才做F64 log和原log_total归一化。本轮保持schema/validator，不伪加字段。原Q16支持点固定p=(39322,49152,58982)/65536，h=(0,1311,6554,19661)/65536；由原emission/transition原字检查。

量化器是坐标独立nearest-grid，边界是相邻支持点精确中点，截在先验矩形内。每个假设质量是两个归一化Voronoi区间长度之积，平均分给正/负初态，然后一次F32舍入。它只由支持点和先验端点决定，在新观测生成前构造；没有真p/h、标签、训练或选择。

证书包含12个有理质量、24个F32词及变动索引、F32精确归一化TV、原initial实际F64 log_joint/joint、实际质量和、对理想质量的原始L1误差及精确归一化TV。浮点原始和可能偏离1，原始L1与归一化TV分开。独立checker从原支持点逐格算矩形面积核定，不调用编辑器。

新NPZ是单独研究lineage，不是Pocket真实adapter。局部输出文件先写原NPZ，stage新NPZ并原加载，再finally恢复原字NPZ并原加载；输入原件/原immutable对象从未改写。保存恢复回执，不冒称HIA事务。

## 数据、信息时点和独立单位

每族16个seed镜像对、每流64步，共64流/4096观察/32独立seed单位。seed继承未执行draft：202701010900000+10000*g+pair；不因旧结果重选。SEED_IDENTITY_REVIEW绑定四类旧协议、24旧区间和48次不交叠检查；不是全仓seed的穷尽证明。

每seed仅一个Python Random，初态randrange(2)，后续转移randrange(8或4)，发射randrange(5)，严格镜像不再抽样。32构造、4096 randrange；rejection-dependent getrandbits调用/bit请求数真实计账。stdlib/NumPy启动可能初始化未用于科学的全局RNG，不能称整个进程RNG=0。

普通actor只接当前观察和自身state；family、seed、mirror、truth、真参数、未来观察不进入actor。数据在同一runner，属于固定数据流约束，不声称进程内隔离。baseline先forecast后step；原continuous.step返回forecast的源码数据依赖不依赖本步观察值，但函数得到观察后返回，所以这里只称因果信息语义，不虚构线上提前提交。

## 完整记录与独立核验

连续4160个state（每流cursor0..64），little-endian F64 joint正好93,717,504字节，负号平面在前、正号平面在后，内层flips→matches。另存三个bank全部log_joint/forecast/readout、continuous全部forecast/readout/summary、oracle和last输出，10个NPY总payload3,150,336字节。不只留terminal，不删除中间状态。

独立checker不导入continuous actor、不跑其DP/Beta表：逐一核state索引/字节hash/EOF、非负有限质量/质量和、实际readout、镜像和每条指标。三个bank走原不变概率域reference；oracle走原独立整数路线并与主Fraction路线比对。独立重算六对象指标/族均值，最后核主聚合。逐row fsync verifier进度；杀死后的未落盘工作保留UNKNOWN范围。

参数均值/协方差只是原summary完整保存；checker不重证这些数值或连续递推全64步精度。机械通过不能替代所缺证明。实际严格浮点动作保留，不因近tie改成理想决策。

## 计账与硬资源

31个固定API入口/完成计数在PROTOCOL.json：连续4096step，三bank共12288forecast/step/readout，主oracle4096，saved bank reference12288，saved独立oracle4096，主/独立指标各384。prior构造/序列化/事务/两次加载/初态probe/证书/独立prior检查另计。constructor和summary成本在预算内，不把零梯度写成零算力；API次数不冒充底层指令数。

worker CPU软300/硬330秒，AS1GiB。owner入口计360秒科学阶段（worker绝对截止355），包含哈希准入、spawn/import、清理和复核。所有数值后代保留leader的WNOWAIT生命周期，先最终PGID signal，后直接reap。packaging独立最多30秒，总owner390秒；H外部420秒只收取外层终态，不代替owned-group清理证明。

working128MiB、完整ZIP_STORED128MiB、两者峰值256MiB、可用盘至少512MiB分别计账。full joint未拆分绕限。正常Colab router公开32MiB产物过小，private CPU600实际RLIMIT_FSIZE=4MiB也不符；legacy RESEARCH表虽保留128MiB，当前官方router未广告该selector。不改profile、不走未广告旧路径，准备ROG boundedCPU回退，环境重新freeze。检查云路由不等于云worker已分配。

失败/超时/UNKNOWN保留原身份和部分文件，禁止缩样、换seed、补子集或重复owner。实际外部exit0、owner清理成功、worker全部调用/输出及独立checker通过，才是完成此诊断；质量改善与完成是不同命题。
