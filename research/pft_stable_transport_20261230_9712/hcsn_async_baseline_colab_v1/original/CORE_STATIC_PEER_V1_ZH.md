# HCSN 七维异步核心独立静态审阅 V1

原审阅对象 exact_async_core.py：13932 B，203 行，SHA256 a9e9543bf627f1337041655477cc17831555d520248973aac7059b2c7e2a25e2。完整读取核心、桥接定理、下一实验草案以及固定 centered/interval_ad/model 源码定义；未 import、AST、运行 stub、真实图点或云任务。

原字节已保存在 review_snapshots/exact_async_core_initial_a9e9543b.py。Root 已审阅并授权 CORE_JOURNAL_PROPOSAL_V1.diff（SHAe29677522b29812ec2909a74a27ba6707da140bd566eee9015fb8356a8889b29）；只应用该差异后，现核心为14388 B/SHAabc525457126f96fd618fbb48b5260f5e00ddd3d06d67840ada3c09d7f2f76ac。CORE_APPROVED_PATCH_RECEIPT_V1.json 记录两端身份。数学常数、调度和141门不变。

## 数学核对

实现的映射是 T_y(x)=x+A(y−f(x))。单坐标恒等项来自同一混合向量 x[owner]；没有把当前版本坐标和旧点观察拼接。residual_row 对正负系数正确选择端点，target−[left,right]=[target−right,target−left]。run 对矩阵/目标及七观察形状的验证保证其有效路径不被 zip 截断。没有删除 A 的微小非零项。

owner=k mod7、s_j=max(0,k−((k+j) mod7)) 保证读龄0..6；事件k之前 history 恰有 z^0..z^k。连续7次成功提交覆盖所有坐标，13事件一轮后的时点是 z^(13m)。失败即终止，不跳过失败事件继续数学序号。130事件、十次诊断和一次中心观察合计最多141；不使用旧草案160门的余量。

D_upper≤5e−6、q=.3、rho=1e−5 给出 D+q rho≤8e−6，epsilon=1e−14 仍留在闭盒内。E0=1/140000 同时覆盖 D/(1−q) 与 epsilon/(1−q)；每13事件递推 qE+epsilon 有效。正epsilon给的是包络误差平台，不是精确根收敛断言。

量化的向下整数商余及偶数判别适用于正负 tie。存储数到 T_i 区间两端的最坏距离包含评价与量化全部误差；超过epsilon或盒就拒绝。完整当前状态的诊断给出 r/(1−q) 后验和单独的原七观察残差。十轮先验小不意味着过宽的诊断区间一定过后验门；budget_exhausted 路径正确保留。

q=.3 继续依赖原整盒证明和 bridge 明示的 mpmath1.3.0 显示转换加宽假设。核心不为任意 matrix/oracle 自动证明收缩；actual binding 必须冻结 DESIGN、49项精确小数、clean_d2、图依赖、原 centered result 与 q 的来源记录。

## 已修正的失败记录

原 observation_started journal 位于局部保护/计时外；开始回调失败会留下 started 记录。两个 finally journal 还可能覆盖原 oracle/事件异常。三个 except Exception 则遗漏 KeyboardInterrupt/SystemExit。

已授权的最小差异增加 emit_journal：记录进入时是否已有主异常，journal失败独立保存在 journal_errors，已有主异常时保留它，没有主异常时终止。开始回调移入保护区，三处改为 BaseException 后原样重抛。观察或事件已完成之后发生日志失败时，完成计数保留，外层仍失败。此设计不能捕获 SIGKILL，也不声称强杀前尚未落盘的内存前缀可恢复。

新增资格应包括：开始journal抛错而oracle尝试0；oracle主异常再叠加finally journal异常时，原异常与secondary记录同时保留。

## 记录范围与接线要求

initial_distribution 只表示来源摘要、A、目标和上下文 packet 的七份逻辑字节；图源码bundle大小另列，未测物理网络。query/reply已编码后解析，commit目前只编码。Arithmetic统计的是显式 op、rounds和number_checks，不等于所有 Python整数归一化、比较、SHA、JSON和日志的基本指令数；完整CPU/wall覆盖余下工作。

每个单行仍须同点完整七观察。实际 observer 对 ClosedHX、equity、first_hit 逐次记录尝试/完成；失败时不能用“正常每点四块”推定四个asset都完成。原源码只调用 centered.point_observer，不调用 Hessian 或旧目标 solver。

_mpi_ 必须从二进制 sign/mantissa/exponent/bitcount 精确转 Fraction；不通过显示字符串或float。量化输入必须编码为精确终止十进制，不依赖Decimal当前精度。后续合成资格、来源冻结和真实实例仍待root审阅及单独授权，本静态结论不替代它们。

