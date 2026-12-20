# Portfolio execution 独立静态审阅

审阅者：runtime_recovery 分工。完整读取四件被审文件，并核对既有 calibration_core 的人口质量、CDF 与采样定义。本轮没有执行 verify_execution.py、取整枚举或 portfolio episode；HIA 调用数为 0。单独授权的 HiGHS 小 LP 探针不是本 sampler 的实验结果。

## 结论

**静态审阅通过，可按下列绑定字节冻结后执行。** 向低失败端点 floor、校准目标误差界、CE 下界误差界和固定 component 的路径语义成立；初次审阅发现的有理输入、CDF 和终点入口校验问题均已落实。

“最优”限定为既有固定候选池、一个线性失败约束下的校准界 LP，不表示未知人口效用或共享神经网络全局最优。非负取整损失是该 LP 使用的 L/M 目标损失，不能据此声称真实未知人口效用必然下降。

## 数学与执行器

两端点 f_L≤f_H，δ=w−floor(Dw)/D∈[0,1/D)。取整后失败上界减少 δ(f_H−f_L)，因此不超过原 ε。低端点本身满足 f_L≤原混合上界≤ε，所以向它移动的整条线段都可行。纯候选完全精确，失败值相同的并列端点也不破坏质量约束。

Simplex 加一个线性风险约束存在至多两支持的最优顶点。最优性保证取整后可行点不会改善校准目标；端点范围分别给期望下界损失≤(7/5)/D、指数矩上界损失≤(21/10)/D。以 η=2、M≥13/100 和 log(1+x)≤x，CE 下界损失≤105/(13D)。原候选界在同时覆盖事件上有效时，适应这些界选择的混合及本取整仍保持失败约束。候选路径原有硬预算由支持的并集继承。

compile_lottery 现先将 weights、candidate_bounds 固定为 tuple，再验证数值类型，避免一次性迭代器在验证阶段被耗尽。权重、预算及界只允许 int/Fraction，排除 bool；before/after、排序、floor 与 gap 均保持精确算术。runner 从 JSON exact 分子分母恢复 Fraction，没有把 display 浮点当作界。

sample_lottery 已检查 bits/horizon/n、非负整数 counts、总质量、表形状、整数 dtype、单调 CDF 和末项 D。非负首项、单调与末项保证全部词在 [0,D]，bits≤60 保证转 int64 和累计和不溢出。根 ID 由一次累计整数选择，重复 CDF 端点正确跳过零质量；component 设为只读，后续始终用同一 ID 索引 policy。强制 emit 与 active 终点达 horizon 的检查俱全。

AA/BB 根彩票与每步重抽反例正确。完整历史后验混合的等价性要求充分历史与正概率事件，正文没有把固定根权重误当后验。条件风险预算也没有在选中高失败候选后被错误重置为根 ε。

## 人口分母与独立回放

旧 core.population 把终端质量补齐到共同分母 D^(2H+1)，H=4 即 D^9。根整数计数再乘一个 D，因此各候选终端分子乘根 count 后求和、以 D^10 归一化正确。D^10 是沿用旧表示的共同补齐分母，不是最简分母或十次非平凡抽取的要求：最后必然 emit 不需要额外随机数，1+2H=9 个整数足够。

scalar_replay 用 bisect_right、显式 calls/state 和 graph lookup，与向量实现的累计比较及 successors 数组是不同实现。它逐条核对同一 draw block 的终端 ID 和 component ID，覆盖早停与最终强制 emit；没有通过再次抽样来选择更好的比较结果。

## Runner 和协议

- 四件源码/理论/协议在科学工作前逐字节比较指定 Git commit；七件既有输入核 SHA256。context、候选 policy counts 与 kernel counts 分别核对原记录身份。
- 固定采用 32768 查看点，遍历 128 context × 两个 profile。原非 optimal 选择保留为拒绝，人口值不参与重选权重。每个合格组合固定 8192 个新 episode、登记种子域和同一组完整 draws 回放。
- 人口质量违约与抽样误差如实记录，不作为改候选、换种子或放宽条件的依据。完成状态与违约计数是不同字段。
- 持久产物保留人口/样本直方图、根分量计数、种子及 draws/终端/component 的字节摘要；不是每条原始路径的明文列表。协议与该范围一致。
- 先保存 running 索引；普通异常保存 traceback 和已有部分结果，产物用独占文件名追加。外部强制终止可能只留下 running 索引和宿主日志，不能解释为成功，必须按原任务身份观察。
- 300 秒、2 GiB、单核配额及线程环境需由实际 launcher 施加；程序本身不提供 OS 强制隔离。本审阅未执行或冒称已核验这些运行时条件。
- Python sampler 中 actual_hia_calls_in_python_sampler=0 与实现相符，不把另行 HIA selector 的资格证据套到整个 sampler。

人工夹具由 15 个有效端点对、6 种 bits、2 个目标组成，即 180 个编译案例；其中 bits≤8 的 150 个组合穷举整数根计数。这是协议工作量的组合推导，不是已执行通过数。

不同登记的 PRNG seed 域与字节摘要有助于可复现性，不构成外部真随机独立性的证明。本增量仍是固定有限模型验证，不是媒体生成、训练或新输入泛化评价。

## 字节绑定

| 文件 | SHA256 |
|---|---|
| portfolio_executor.py | 341605d26f24ededeb222bc09d69dd0beaf044d319f171c9256f671878c5427e |
| verify_execution.py | 58653fa71cc35c25a631b6c0cb5d44c0845a40ad205df3e9f3f5da2664a7f752 |
| THEORY_ZH.md | 2a817843ac9eadcb026098af8da0a20fdfeb704eae1df7ffca5aa87efefcc80f |
| EXECUTION_PROTOCOL.json | 176dd3808a3b241d43f8750cc877ad183282cb9ddb90af623441addd300c49a6 |

被审字节改变后，须增补变化内容的审阅。新 portfolio 实验执行次数为 0；本报告没有修改这四件文件或已冻结校准结果。
