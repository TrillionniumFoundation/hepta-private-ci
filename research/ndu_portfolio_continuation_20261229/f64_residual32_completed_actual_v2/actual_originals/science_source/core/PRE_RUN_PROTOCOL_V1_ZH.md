# 精确 F64 残差模块：源码与固定资格计划 V2

状态 SOURCE_ONLY_NOT_AST_OR_EXECUTED。作者只写源码、纸面证明与元数据；没有导入候选/fixture，没有求值有理根、cosh、log、isqrt 或任何数值参考。
本包不是新的原生求解器，也不是现有生产核的就地补丁。原 numerical_error_bound=None、负结果和 UNKNOWN 保持原件。

## 1. 阶段边界

本次交付为7个小运行模块、1个固定fixture源、完整方法/手算锚/wire合同和两份原Rust basis。
候选只接保存的 u64 字与计数，重新建立精确实数方程；不读取原生自报 residual，不调用其solver。
成功仅证明当前词法输入字定义的实数根被包围；不认证这些字确属某次native调用。
真实来源绑定、同profile/law/候选输出对应、host成本、概率投影及上游critic误差仍需各自证据。未知不能补0。

ROOT独立数学/源码审阅前，不运行包括fixture工厂在内的任何候选函数。
本包不含另一套通用runner、运输、Git ref或provider接线。后续由Runtime复用已审监督/保留框架，绑定具体新RUN；不可借旧成功回执给本模块执行权。

## 2. 固定32调用

必须依次固定10个正例和22个拒绝例，见fixtures/fixed_cases.py与MANUAL_ANCHORS_V1_ZH.md。
每个case至多一次enclose_residual；正例期望完整ResidualEnclosure，拒绝核确切名义异常和首拒code。
正常每调用operation_limit=4096、调用前monotonic_ns()+5秒；
R21只把操作帽改1，R22只把deadline改0。不得把任意异常/超时记为预期拒绝。
每个将来的调用要先记录entered和固定输入字，后记录returned/refused及实际work；每阶段增量保留。
同名case不得因结果差或资源不足重试、更换输入/参数、调整阈值或增加fixture。

正例是“合法输入应成功”的待验证目标，不代表五秒内成功已经得到证明。
R21预声明attempts=2/completed=1，R22为1/0；只测试早期预算与预先到期，不冒称中途超时注入。
任何一次实际意外失败都保留原primary/tb与secondary；不能用保留失败覆盖第一科学异常。
有系统性clock、预算、输入来源或源码身份问题，资格失败/未决，不通过后续新科学调用补救。

## 3. 固定检查层次

先保存全部32个固定输入，再开始候选；候选阶段不导入任何新oracle模块。
全部候选完成后先封存输入、每行候选记录与10个正返回数学wire，再进行只读关系检查。
若候选失败而流程提前停止，保留已完成原件与未尝试案例名单，不伪造完整32行。
检查不调用enclose_residual或原生kernel第二次。

每个成功结果检查原位字、完整20坐标、可空项、work以及DENY_ALL/null字段。
解析线性根与次正规/稀有计数锚用独立小有理等式核；sqrt5例用平方不等式核。
P07/P08/P09的根恰为0，不能用候选的误差估计代替这个解析根。
P10的粗界只是符号/尺度锚，不把相容性单独写成超越函数高精度独立验证。
全域向外正确性来自可审证明/源码；未来若要增加另一独立高精度oracle，须另预声明代码与预算，不在这32调用后私自追加。

## 4. 资源与容量

核心固定逻辑上界4096尝试；全域成功路径纸面原语数≤1643。
每个失败包含实际失败尝试；32次的保守声明总尝试上界为32×4097=131104（含每调用一次首越界），不是已测数字。
R21/R22更小，但不以提前假定短失败来降低总体声明上界。

模块每个primitive前后有持久合作deadline；单个bigint原语无硬抢占保证。
预拟资格科学phase180秒覆盖32×5秒及元数据余量；tree240/outer300只为下一具体RUN的拟定，当前没有观察到进程或资源。
建议同已审框架至少1CPU、AS512MiB、单文件4MiB，实际资源/版本门由Runtime与ROOT另绑定；不凭文本声称aggregate memory受控。

数学wire每正例≤2621773 B，硬帽3MiB；输入MNI1≤118 B。
若未来保留Base64 JSON，每份数学wire的Base64≤3495700 B，加64KiB元数据仍<4MiB。
这不是任意十进制Fraction JSON的界；必须保留规范binary或有界Base64，不调用无限制十进制repr。
十个正例wire总量小于30MiB；建议科学总帽64MiB，以保留候选/异常/源/资源/封存元数据和一次未预期返回。
具体公开/私有名单、正常/失败文件数及manifest自身计容仍是后续wrapper的单独可审门；不能用上述建议当未写的运输合同。

## 5. 源码不变量与发布边界

7个runtime模块间仅精确类型/有界有理算术调用，无Torch、numpy、Decimal、host float、原生库、网络、subprocess或文件写入。
公开整数word不自动包含物理receipt。输入来自私有保存记录时，发布白名单须另审，本包不授权公开该记录。
原F64字必须保存；原native profile/law digest须按原Rust版本单独验证，不与本模块MNI1混同。
core.source_words、数学wire和错误work均不可被重写成已有旧experiment的numerical_error_bound。
所有作者文本先缓存并以immutable blob交付；这不是本地磁盘fresh读回、Python AST通过或实际执行。

## V2 绑定说明

旧文件名和 Python 名义 namespace 保持兼容；source_revision=LOGCOSH_INTEGER_V2 与完整新 freeze 区分版本。旧32输入正文未变，原失败作业保持 failed。新候选须用20类 Work 与1643成功纸面门；5秒、4096及原资源不变。原V1 readback与全部旧正文由父87件不可变包保留，当前不执行任何候选。
