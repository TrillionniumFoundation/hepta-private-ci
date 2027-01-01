# V8 九调用与独立 log 参照执行前协议 V1R2

## 1. 状态、历史与准入对象

本包仅准备，没有执行 V8/Python 数学函数、资格、采样、模型、数组或作业。原 Python 八例方案和 V8 八例 tree 11b38046101a509bdf64a3dfceb598b62a4dee11 保留，均没有由本包获得执行证据。V1R1 只在第一次实际执行前追加主线程指定的一个负漂移例并扩展 V8 留存预算；不改变生产数学核心、原八例、1024 项长度、门槛或算法。V8 资格与 Python 资格必须分开报告。

生产核由独立 tree 9f6785f3edf232f037e5257076854a075f8588e3 绑定：
brownian_laplace_box_v8.js，blob f860cf1a4074debb2a3040fb4c8ca21069446bcf，
17411 B，SHA256 625e689fa48f2f89642b56308e303327827c34ba1f943674c3b82763636323df。
该文件路径为 brownian_laplace_v8_core_v1/brownian_laplace_box_v8.js；本包不复制或修改生产核。外层必须先完整核其源身份和本包 freeze，才能显式构造 core=createBrownianLaplaceV8()。

资格接口：
createLaplaceNineQualificationV8().run(core, requestsText, trace)。
requestsText 必须与 REQUESTS_V1R1.json 全部 4089 个 ASCII 字节（含末尾 LF）相等，其 SHA256 为 7c427d281083dfa8df422e2f3b47d8224c0bfb24c60f524ffab29d0e3565b737。trace 是初始空普通对象。每 factory 实例只允许进入一次；失败不能另建实例重试。文件自身仅定义函数，没有自动调用。API 的源真实性由外层冻结负责，函数不认证任意传入对象。

## 2. 固定九调用

所有几何均为 rho=(1,3), distance=1，除明确的拒绝请求变异。前八个 case 对象与原请求逐个完全相等，只在末尾追加第九个。

| 序号 | 请求差异 | 预期结果 | 核主要 Work |
|---|---|---|---:|
| 1 | q=(1/2,1/4) | enclosed；独立 ln2 正例 | 3972 |
| 2 | q=(1/3,1/9) | enclosed；独立 ln3 非 dyadic 正例 | 3976 |
| 3 | q1=q2=1/2 | ROOT_BOXES_NOT_STRICTLY_SEPARATED | 3933 |
| 4 | q1={1/2},q2=[1/16,1/4] | UNIFORM_POSITIVE_VARIANCE_NOT_ESTABLISHED | 3936 |
| 5 | conditional_on_hit 合同 | InputRejected | 0 |
| 6 | q1 下端为 0 | STRICT_Q_INTERVAL | 10 |
| 7 | rho1 非规范 2/4 | CANONICAL_RATIONAL_REQUIRED | 1 |
| 8 | rho1 分子 2^128 | INPUT_BIT_CAP | 0 |
| 9 | q=(1/4,1/8) | enclosed；负漂移 | 3972 |

前三个 enclosed 的方差均严格正。第九例还须确认输出 mu 上端严格小于零，避免只验证包含某个点而漏掉有符号输出。第 4 例包含第 1 例的合法模型，not_established 绝不等价于无模型。

计划九个核 attempted、五个正常 returned（3 enclosed+2 not_established）、四个预期 InputRejected。主要 Work 合计 19800；25 次核 log 级数、2400 项、20 次范围缩减、6 次 isqrt。每例保留完整结果和 trace，包括生产 helper_steps；API attempted/returned/validated、enclosure_completed 与各层统计逐项核对。上述都是预期路径手算，不是运行数据。

## 3. 独立 oracle 与负漂移

只求两个普通 log 级数：m=2 和 m=3，z=(m-1)/m，N=1024：
L_N=sum(j=1..N) z^j/j < ln(m) < L_N+z^(N+1)/((N+1)(1-z))=U_N。
尾界由余项分母至少 N+1 和几何级数给出。此路线不调用生产 log、atanh、2^256 舍入辅助或 isqrt；也不把生产结果当参照。

前两例记 L=ln(m)，精确关系为
k1=L，k2=2L，v=1/L²，mu=1/(2L)，sigma=1/L。
代回 rho_i=mu*k_i+v*k_i²/2 得 1、3。

第九例复用第一例已完成的同一精确 ln2 区间，不再求级数，不提高项数。其
k1=2L，k2=3L，v=1/L²，mu=−1/(2L)，sigma=1/L。
代回分别得 −1+2=1 和 −3/2+9/2=3。负 mu 区间端点为
[-1/(2L_N), -1/(2U_N)]，负号后顺序不可沿正倒数原方向照搬。新 q 是未条件化的首次到达 Laplace 量，不能混入 conditional-on-hit 数据。

每个原 log oracle 恰好 1024 项×3 次有理操作、尾界5次、五盒12次，共3089；第九例只作14次缓存区间变换。合计独立级数2048项，有理操作6192。新增一次 oracle 参照调用不等于新增一次 log 级数：oracle_attempted/returned预期3，oracle_series_attempted/returned预期2。原 ln2 未完整完成时第九例拒绝取用缓存，不重新求它。

十个区间端点均以独立 BigInt 交叉乘法比较，生产盒必须包含整个参照盒。完整 log 上下界和五个参照盒均保存为十六进制规范有理数；两份生产正例的原结果/trace完整保留。第九例另保存完整参照盒与已缓存来源案名，不把缓存宣称新观测。

## 4. 位宽和有限工作

记 L_n=lcm(1,...,n)。L_(2n)/L_n 整除 (2n choose n)，对 n 为2的幂递推，L_1024<2^2046。m^1024<2^2048，因此各级数和与尾界存在小于2^4094的共同分母；1025=25*41整除L_1024，尾界同样成立。0<ln(m)<2给分子小于2^4095。

规范级数分数限4096bits，倒数平方等参照限8192bits。未约分临时整数另限16400bits；不能把规范分数门冒充所有临时整数门。Euclid 每次最多32770步，每个oracle的除法累计上限134217728，attempted/returned另记。主要有理操作不等于全部整数/约分/分配/比较指令。

本九例的核心根为 n/2^256，n<2^258；按生产有理式可界定方差分子/分母少于约780bits、mu少于约1300bits，sigma端点少于260bits。checker用2048-bit规范核心分数准入作更保守限额，未修改生产核一般8192-bit合同。比较交叉乘积另有16400-bit门。所有数学判断保持BigInt，不转成Number近似。

## 5. 执行前扩大 V8 留存预算，保留完整原件

本 V1R1 的总持久留存上限为512KiB；这只是V8记录预算修订，与Python八例/64KiB历史分开。不得在运行后改预算或删掉完整参数盒来宣称通过。

单案上限依次为65536、65536、16384、16384、4096、4096、4096、4096、65536B，合计245760B；非case元数据上限8192B，九案JSON连接额外不超过10B；完整核心资格结果另强制不超过262144B。因此即使各案/元数据到上限仍不超过256KiB。外层来源冻结、完整工具输出、观察成本与终态保留另预留最多256KiB，总计512KiB；外层自身必须核该总门。

执行前字段估计：每个独立参照至多10个8192-bit有理数，十六进制字段连同结构小于42KiB；log参照四个4096-bit整数另约4.2KiB。上述固定核心盒、log见证、统计和字段均可用16KiB包围；每个正例在64KiB内。负例复用已保存ln2，不重复其级数记录。核心声明ID及消息由固定请求/固定源限定，未接任意大外部字符串。

运行时仍保留独立cap拒绝：若实际字段违背该预算，则资格失败并明确诊断未完整保留，不另行调大重跑。所有成功路径必须保存完整原结果、trace、oracle与根入口终态。not_established的partial不再省略成引用；原八例source-only压缩草案仍留在原树，未执行。

本函数不提供OS wait4/CPU/RSS。外层保存实际可观察墙钟、执行/工具终态；CPU、RSS、后台服务费用不可取得则为null。不得借BigInt登记操作数估计这些费用。当前状态是准备，尚未调用生产工厂、资格或数学函数。

## 6. V1R2 唯一诊断接线修正（未执行）

V1R1 tree e3be675111598dad918ec8a4ec3b737a517a41ac 保留。独立 peer 指出，正常返回值若在状态断言失败之前只存局部变量，会遗漏 wrong-status 或本应拒绝却返回时的完整结果。V1R2 在核心调用正常返回、core_returned 计数增加后，立即执行 record.core_result=result；后续原同值赋值保留。源码只有这一条赋值增加；九请求、核心、独立oracle、1024项、全部科学门、计划计数及512KiB预算均不变。当前仍0运行。
