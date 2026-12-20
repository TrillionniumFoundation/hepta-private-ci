# exact-real Phase II v2：独立结果核验合同

状态：完整源码和输入已准备，**核验器未执行**。ROOT 唯一执行与 Git ref 写入者。源为405行/31,583B，SHA256 `17fd3ac4a025f0eb3d705ae658041197e6fc88a512c5ca9fc906f01a262e3540`。Phase II 同伴已独立只读全文，未见核心科学错误。

## 冻结结果与核验范围

ROOT 已观察 v2 原进程 `05dd28 → session50373 → c10094 exit0`，八原件共325,845B。CANDIDATES为251,176B，SHA256 `f22af335d42fd39a6f36a2c2a7fe5c56bd766faa9822fa006c149f9b3ef36181`；EXACT_COMPARISONS为56,918B，SHA256 `48253aede21d00fdb393f70f2870881186c6f831b9c0b99a335a3f6ae4ca26d4`。核验输入固定18原件共1,353,140B，源码固定它们的bytes/SHA，执行前后全字核验。

ROOT观察到mean训练候选在主implicit NDU上高于NDU训练候选；原mean选ray0，NDU选ray1，原因是NDU ray0的32原κ非负但guard row6略负。核验器将独立重建这些结论和精确区间，保留这条负结果；未执行前，不把ROOT的观察称为本核验器已验算成功。

不修改原结果，不重跑SLSQP，不创建新策略。ROOT另做的最大可行前缀v3已经有自己的实际证据；它不替换本次v2的26条原射线，不被纳入此checker。

## 独立算法

check_results.py仅导入标准库，不导入生产优化源、原R、Torch caller、Torch、NumPy、SciPy或任何项目模块。作为输入列出的旧源只读取原字作来源核验，绝不解释执行；无动态import、AST、compile、eval或exec。

1. 直接解析原670,503B ZIP，核16成员和内置身份，重建8×73原叶、32κ、Q32净终值、72节点及原7公开组。public observation与actor feature保持区分；费用只在φ内扣一次。用保存F32词独立重算原Hamilton16分配并核leaf law。该law只作独立参考，不授予实数连续共享头类成员资格。
2. 由原index3精确q和tau得到γ=tau/16。对两个保存raw endpoint，在latent p坐标重新计算uniform射线P15修复与因子。生产者用q-slack，checker用p-slack；二者相差正因子11，因此修复比例相同。
3. 按原叶path直接展开μ_i(t)的A/B/C：根STOP为线性，其余为h(r0+tΔr)(c0+tΔc)。乘原quality后求和并减原κ，独立得到32原式；再按质量范围归一、减δ64/s与γ得到24 guard式。**不用生产者的系数来决定可行性**；保存系数只是待核结果。
4. 对26射线×56式，核全部1,456个完整前缀最小值。检查0、λ、所有内部凸顶点，逐项比较原分数、顶点索引、λ、完整q、可行标志与最终选中q。报告保留负guard的行号、精确最小值和发生点。
5. 对原index3、原Hamilton和两候选四policy各核32质量门，共128门。三个profile分别重算12cohort、96根、768递归节点。mean/MV精确Fraction；implicit用独立80-bit整数格点二分和中心方差Σπ(x−m)²。生产者R使用二阶矩减均值平方；checker不调用原R。共1,536次逆像、40,960二分步，全部root/global区间要求完整分数相等。
6. 所有候选对两参考、三个profile的delta区间和正负标志逐项重算。另报告mean训练减NDU训练的三个精确delta，明确主NDU上的真实排序，不把训练标签当成优胜结论。

八条保存梯度记录只检查菜单和已保存误差的算术，不重新计算梯度。保存eligible ray之间的binary64排名须与selected一致；**不重放SLSQP，不复算binary64目标或未单存的seed数值排序**。最终精确质量/NDU独立重建才是本核验器的证明内容。

## 执行与有效预算

INPUT.json已绑定18原件、当前checker源及唯一新输出目录。PROCESS.json提供ROOT可直接提交的正常exec_command请求，使用已存在的 `/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3 -I -S -B -u`，固定CPython3.12.16。无需H、SSH、Colab、Kaggle或网络。

工作CPU25秒/wall40秒，封口CPU28秒/wall43秒；RLIMIT_CPU30/31秒、AS512MiB、FSIZE1MiB、NOFILE64、CORE0、单CPU affinity、nice≥15、alarm45秒。RLIMIT取继承限制与声明值的较小值，不能抬高既有限制。wall起点在标准库imports后；CPU采用实际process_time，RLIMIT覆盖整个进程CPU。无cgroup和额外watchdog，不声称已有这些控制。

所有有界科学计数在工作发生前检查余额。完整成功要求路径多项式112、射线26、质量最小值1456、最终质量行128、cohort12、局部递归768、逆像1536、二分步40960。输入单件≤2MiB、联合≤6MiB、stdin≤32KiB。四输出各≤1MiB、联合≤2MiB，create-only、fsync、全文回读。输出CHECKS.json、RESULT.json、RECEIPT.json、MANIFEST.json；manifest不含自身。

只有**原checker进程正常exit0、四件全部原字回读、完整manifest与namespace闭合**才是独立核验成功。失败保留实际prefix与原终态，不加预算重试，不把先写出的RESULT替代正常终态。

## 范围边界

通过只证明冻结v2的保存law、整段质量判断和12cohort精确区间正确。它不证明SLSQP全局最优，不证明NDU训练优于mean训练，不证明F32/实际forward/fine64实现，不验证真实随机源或成本，不授予部署。v3的改进另有证据，不能覆盖本次26条原射线及负结果。

完整理论与P16引理位于同一workspace的continuous_policy_ndu_phase2_review_v1/REVIEW_ZH.md。其中上界类限定为固定核上的box4精确实数连续头；Hamilton16仅独立参考；实施TV条件逐context；原训练CPU25秒由两次搜索共享。
