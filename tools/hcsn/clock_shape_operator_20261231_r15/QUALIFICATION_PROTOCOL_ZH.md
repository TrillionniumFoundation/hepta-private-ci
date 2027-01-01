# R15 固定常漂移状态时钟：事前资格合同

状态：本文与qualify_clock_shape.py为新固定源码，尚未执行本资格。逻辑请求hcsn-clock-shape-r15-20261231-v1。理论936c275c、独审9350d8c7、纯库08e8f5ae；纯库SHA256为dbd2d987233b3b87a949e6f6e77e614ad4c17a25ad6f99b3c1a30f4f8eb53b98。error_kernels.py为25dd00d7，SHA256 9f26cb3e4ecf446ec659d0c9f395745f29f3733dc883d1c1cd7afa6591d4eed8，已有独立126项资格。本次不重跑该资格。

## 不变科学对象

beta=1/2、alpha=1、a=17/20、D=8/25、h=1/5。操作漂移为负beta，奖励exp(-alpha*x)，物理时钟s*(1+vartheta*f)。分支预先固定[-1/2,1/2]。只验证常漂移指数控制，真实金融场五矩另待构造。

C目标固定{4/3,3/2,7/4}，rate目标固定{37/100,21/50,47/100}，Fano目标按(1-h*rate)^2*C精确形成。完整区间A+B*vartheta须在整分支严格负，所有目标严格落在两端像内。三个共享形状各做一次解析二次反演，名义根与真实根残差界分开保存，真实根距离上界须<=1e-10。禁止调整分支或扫描目标。

## 字段与验收

ABI为hepta.hcsn.clock-shape.vartheta-scale.le.v1，两个参数依次为vartheta、s。3×3×2格式=18个字段，F64为16B，F32为8B。先编码vartheta，再依据实际解码vartheta的均值显式给s候选。F32使用Python二进制64转换后struct.pack，未声称是精确实候选的单次最近F32舍入；资格只对实际读回字节负责。

每件写入proposed、逐字读回、解码两坐标，再用完整有向区间包围实际rate、Fano及C。三项绝对误差均要求F64<=1e-9、F32<=1e-7。18件和全部门通过、源postflight通过后，才逐字复制到qualified；全局RESULTS.accepted为准，runtime_adopted始终false。任何失败保留已生成字段、已有观测、实际计数与失败前缀，不换门或换目标补跑。

8个固定负控：常奖励退化、C=100不可达、零/负Fano、零rate、不应期最大rate、非正s、超出严格形状域的vartheta=1。直接闭式A与五矩重组A另做一次区间相交一致性检查；这是代数一致性，不替代独立理论证明。

## 成本与资源

科学20秒，包含模块导入、全部算术、编码和中途进度保存；程序从最早入口设置默认且解阻塞SIGALRM60秒，不延长，覆盖源检查/最终读回和结果写出。AS硬软128MiB，CPU55/59秒，单CPU实际亲和性，CORE=0，FSIZE=1MiB，无子进程。外层须绑定同一实际CPU并提供不超过70秒的独立终止机制；正式provider自身固定600秒合同另列，不能伪报只申请20秒云资源。provider采集/归档成本独立于此程序60秒，须另受正式合同约束。

成功计划：1次五矩、1次指数核（实际计算50项和全部5个核）、3次解析二次/整数sqrt、6次形状编码、18次尺度提案/编码和18次实际字段观测。总入口预算还包括8个预期拒绝：shape_queries30、branch_checks2、algebraic_inverse_calls4、physical_observations19、target_admissions13。admitted_attempts表示预算获准入口，包含预期域拒绝，不冒称全部操作成功；all_attempts另保留预算拒绝。完整区间运算/舍入上限分别5000/20000，源码列出所有剩余硬限。0 BP、GD、有限差分、迭代求根、ODE、路径模拟、新金融场调用；不能将3次解析根说成0求根。

仅使用独占同名请求目录，拒绝/tmp、RAM文件系统和符号源，开始前至少2MiB输出空间。每个文件<=1MiB、每次落盘fsync并逐字读回，保留STARTED/PROGRESS/RESULTS/EXECUTION_RECEIPT、所有候选和合格字段。所有三件执行源码前后SHA绑定。强制终止只能保证已落盘前缀，不假称尚在RAM的内容存在。

优先HeptaRuntime正式Colab/Kaggle source-only入口；三件Python来源合计约44KB，未携带外部输入，不借链接或压缩绕过准入。源全文独审与正式传输/外层资源绑定冻结后才发起唯一新科学请求。旧UNKNOWN任务不重放，也不采用其结果。全部成本均保留，一个闭式控制不能证明多模态训练优势。
