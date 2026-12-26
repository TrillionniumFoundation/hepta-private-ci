# fixed48 UJI 200 对：冻结比较接点

本包只交比较绑定与说明，不取得数据、读取样本／标签、运行模型或候选，不做 H／宿主／ref 操作。它供原 data-only 取得／转换与原 Owner 薄接，不是新的执行器或许可。完整 pins、计数、上限见 UJI_FIXED48_COMPARISON_BINDING.json。

## 1. 独立后继与原域保持

资源正文 a49dd5f203334b8df74c3be131fe1342c1ba17ca／7630c7feff1142edd933bee0d406921096c2bb01，及 API bfda067e992255b5dd7c5c9e5fb77a06f7b48407／635562abdc96db8c14b37da809784130e1961901，均已从正常 ref 全文读取并核原 bytes／SHA。原 UJI 注册 b6378e05a1a490acb705bef524b3d34a23217bf0 要求旧 risk actor 校准成功；该门未通过，旧提案仍 park，失败不覆盖。

本新合同只固定“原 (4,8) 完整 pair → 持久保留 → 新 stop4 左头／原 stop8 右头”。HEADS14168B／6a04cd7f1d4b4084f0b4bf687ee8cec529e2e6266b4ab2c94b9fb424c4946a27，原模型10664B／2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74，参数不变。fit0参考3958B／79b62c80cf69928f3bcccf3d9f5ff9f223824a50e481fb1c338d50154e9003c0 的正常 publication 为 fc287bbc26a10812e0480c031c6fb27908c61fea；这里只读取 outer 元数据，不读取该样本。参考存在不等于实际 native parity 已通过。

源码沿 fixed48 outer 3e7aa9f36c7db95bc5b62f3a19cccca510b41953，含 c1f7eb37 的五行15坐标守恒补项；复用 Owner6b52886a，不沿用旧计划误指的 Owner7。没有新头选择、RISK/FIT读取、alpha变化、再拟合或阈值搜索。

域选择沿原转换器920ed006：全部20位官方tst作者、两次 repetition、每次十个数字，400数字／200对；原哈希排序及相邻配对、每作者十对不变。完整11640条 roster、域内与旧10992个PEN payload碰撞均需实际准入；重复只报告，不删换。Y-up／80位十进制／笔内弧长等转换不宣称旧PEN预处理逐字同一或在线书写时钟。

HEADS 的 training-data digest 和 native 既有 data_sha256 都保持原8f6569b68329e2540a22d519b27245fe597f337d5a79379ba7d0d07711eb0c85。UJI身份单独绑定：原件→转换receipt→有序row/raw32→stdin SHA→Owner→checkpoint→最终pair；不能改头部伪装在UJI训练。labels／writer／site不进入预测；行序号只能命名证据路径。先冻结并保存全200行输出，后读独立LABELS评分。数据解析阶段已为数字资格读字符字段的事实保留。

Root现已报告原件取得正常提交811d1a3b2fd58120f0cc0d962ed4097767a26c90，0转换／模型／fit。本作者没有读取这些原件；来源不同不等于统计独立或全局未曝光。

## 2. 一次真实调用与失败分母

每对只运行一次 anchor48。其内部原 Fixed(2) 真正完成左4／右8、两个 paid Emit；完整持久化原pair就是耦合 comparator。原计算完整计入候选，不称免费reference，也不虚构单独baseline服务的墙钟／能耗测量。正常上界为200portfolio、400child begin、2400point、400原paid Emit、200新左头、0risk；旧双臂risk actor的400／4800账不可套用。

可恢复optional失败只有在原pair完整保留、最终实际返回及Owner／证据链闭合时，才以原pair计分；差值恰为0，已花新头／加载／恢复费用照计。硬kill、FENV拒绝、deadline、持久化失败、缺最终输出或收尾不闭合，都不是成功fallback。必须保有全200行完整paired outcomes才能接受；否则保留原失败与行号，不删行重新归一化，不拿离线teacher补交付，不自动重跑。全部fallback的矩差为0，无法通过严格改善。

失败选择可能只移除收益而保留损害。这里只用实际最终选择结果，不假设失败独立；旧cal128的90／91删除余量不转移到UJI。潜在理想头仅在真实baseline-fallback域满足 m_selected−m_original=1_success(m_ideal−m_original)，并不蕴含全域平均改善。

## 3. 固定同 μ 三门与20作者统计

每行两个错误为 e_L,e_R，固定 r=1−(e_L+e_R)/2，η=5。定义 d_i^L=e_selected,L−e_original,L，右侧同理。n=200、ε=1/512：

μ_k=(511/512)U_200+(1/512)δ_k，
E_{μ_k}d=[511Σ_i d_i+200d_k]/102400。

左右各200个整数分子必须≤0；另核每行右十个F32字和类逐一相等，完整锚定域应给右差恰0。联合矩的全部200个同μ上界必须严格<0；不能减两个独立worst，也不能逐内部节点换条件μ。

评分只复用原已接受的共同外包原子1、t=exp(−5/2)、exp(−5)及原 argument／source／receipt pins。对每原子先合并有符号系数 C_k=511Σ_i c_i+200c_k，再按 C≥0乘上端、C<0乘下端，除102400得U_k；零系数精确0，fallback不产生虚假区间宽度。不能用F64 exp/log替代、遇零附近再选精度或改阈值。

若U=max_k U_k<0，凸包内同一μ有M_new−M_old≤U。因0<M_new、M_old≤1，令x=(M_old−M_new)/M_old，有
CE_new−CE_old=−log(1−x)/5≥x/5≥−U/5。
这是无需新增exp/log的同μ CE下界；uniform CE另列，不冒充worst-μ。它只针对固定终端正确性效用，不是一般递归NDU或总体泛化保证。

固定报告全20作者的左右错误、四格joint counts、改善／损害／不变、fallback／失败、矩差区间与资源。各十对使作者均值的平均等于200对uniform均值；该恒等式不提供独立性。没有把200对或400数字当IID的置信区间、bootstrap或事后最坏作者门；簇结果不用于筛站点、换样或再选候选。

## 4. 模式B上限与模式A边界

本次是预先共同资源帽内的纯质量任务B，不是把含费用utility换名。原单对15槽上限：
[24,2,288,576,576,288,288,288,288,960,48,288,288,12,1152]；
增量21槽：
[1,24,48,1,1,48,48,480,480,9,0,0,0,0,0,0,0,0,0,0,0]。
200倍总上限与完整字段名在JSON。原左头不能退费。每对还计原argmax18、守恒checked-add30、原模型load1及最多48次softplus exp／ln1p；HEADS全14168B哈希、1758次F64 decode／finite和144次scale检查，不能只报480乘加。同线程FENV每调用两次、合400次另账；新读出／效用无新增exp-log不等于原网络没有非线性工作。

checkpoint逐对结构帽：32768B，两固定名字／一个payload inode，3open、64read、32write、2seek、3fsync、1link、14显式metadata、4canonicalize、3hash；短读的申请字节上界2,097,216，短写申请1,048,576，返回字节另计。200对unique payload≤6,553,600B，双名称逻辑总量≤13,107,200B。失败前缀同账；标准库内部调用、File Drop close errno不冒充已观测。原控制、复制、identity、JSON、FENV和交付不得藏进15槽或记免费。

冻结comparison-only运行帽：原Owner，单child，最多200次；各Owner90s，native60s／tail1000ms；全局work540／final580／H600s、MemoryMax8GiB／CPU200%、controlled read8GiB／200000calls、controlled write1GiB、evidence512MiB／2048文件、逻辑磁盘2GiB。单stdin256KiB、stdout256KiB、stderr64KiB、receipt1MiB；最多3native JSON行、每行64KiB。RESULT16MiB、比较4MiB、作者表64KiB、MF1MiB。每对五原件及双checkpoint≤1,712,128B，200对342,425,600B；另四总表22,085,632B，合364,511,232B，剩172,359,680B供固定身份／源／尾证据。

这些是新200-call薄接必须逐字段落实的门，不是旧五次资格outer已支持200次，也不保证200次能在540s内结束。时间不足则保失败，不能抬帽。1000ms尾部不是fsync／交付最坏时长证明。磁盘仍是采样＋末次严格清单，不扩称连续峰值／外部writer排除；应用层I/O账也不包含所有内核I/O。若原任务需要更强保证，相关门未闭，不准给full_B_pass。物理价格／能耗／费用优势未知，不能写0。取得、转换、既有编译是独立已计阶段，不凭本比较声称原ZIP到用户的端到端成本。

模式A不能由B推出。候选保留原计算并追加加载、持久化和头，不能把额外费用摊给虚构baseline或冲销原左头。固定右8、左至少4、总≤12已强制(4,8)：收益检验的是prefix-matched readout。未来动态actor必须对比同decoder／同完整预算的fixed48强baseline，本次不能宣称动态分配胜出。

## 5. 剩余接线是事实绑定，不是再选科学参数

沿现有data-only取得／转换完成原件、roster、输出及碰撞准入；沿固定48 outer取得真实四例／fit0 parity和保留ELF；复用原Owner／Reader接200个固定调用、全部raw receipts／checkpoint和评分。HEADS、训练数据头、输入选择、η／ε、风险门、失败规则、资源上限已经固定。

还需Root绑定：实际转换receipt；实际qualified ELF/runtime和fit0接受；原两个exp160证明；最小200-call glue落实本上限的来源；200行真实返回及H／EOF／最终MF。任何缺项不能靠source审批补成功。没有新Owner或审批层，也不覆盖旧risk actor的calibration失败与park。当前没有本后继UJI模型结果；本作者未读任何UJI样本或标签。
