# 本次保存重建输出的精确提取与一次组合

状态：七个运行模块与三个 owner 已由 root 全文审阅；本包保留已完成的
stdlib31 实际，真实 Tensor 提取在此文冻结时尚未启动。新增 Torch24 草稿
不是前置，不执行。原训练、原 gate27、root 的路由选择及重居中均不重放。

## 1. 实际输入

原 producer 为 rog 作业 `1a2d36f4e93-5600-28fb`。20 件输入合计
15,840,955 B，其中 12 件 Tensor 为 15,661,572 B。每件实际 pin 来自
priority20 原包及其完整 artifact manifest；原 RESULT 登记的15件中只读取
INITIAL、FINAL、HELDOUT_INPUT 各4件，不读取 CURRENT/GRADIENT/GRADIENT_POINT。

另8件是 RESULT、SOURCE_BEFORE、SOURCE_AFTER、SOURCE_FREEZE，以及
initial/final × validation/test 四份 EVALUATION。输入和输出 shape、CPU、dtype、
64行次序、speech lengths、mask、generation、来源/target完整逻辑 word identity
都由本包运行接口检查。源 freeze 为14334 B / 7e6240b4cd4f12211c86135d2780493c093088e3555564c2fce58b339143d396。

`BINDING_REQUEST.rog.proposed.json` 中原路径由已保存 scientific argv 与已读
Evidence/transport writer 推得，尚不是新远端 stat 观察。实际 binder 对20件逐一
完整读取、核 pin，再复制到新的0700目录中的0600同名文件，逐件 fsync/回读。
它不会覆盖原件、ledger、cache 或本次以外的目录。全部原件及七模块有 after 检查。
`BIND_RESULT` 仅在完整20件和 before/after 接通时 PASS；worker 绑定它的完整 pin。

原训练记录已经出现 speech validation/test MSE 上升。此提取不删除、替换或
重定价该负结果。保存件本身不含新的真实计算费用承诺。

## 2. exact-real 对象与机器端点

每个 binary64 word 精确提升为 N/2^1074，NaN/Inf 拒绝。每行在有效 mask 上计算

  y0 = -1/4 - alpha mean((old-target)^2),
  y1 = -1/4 - alpha mean((new-target)^2),
  A  = alpha mean((new-old)^2).

image alpha=1，speech alpha=1/2。所有保存的 padding word 也验证范围，target
padding 必须0；长度和mask必须为同一前缀。由真实平方恒等式，实数输出组合具有
y(w)=y0+(y1-y0+A)w-Aw²。保留每行完整 y0/y1/A，不把两个模态的原始输出相加。

原 machine MSE 和 continuation 四个端点 scalar 原字独立保存，并报告相对于
上式 exact-real 的残差。没有把已舍入机器终值当成同一条精确二次曲线的端点。
没有构造新的 machine 混合 Tensor，也没有声称新混合的FP执行误差已经闭合。

128 原子为 image64 后接 speech64 的固定等权经验 law。不同模态的样本不是同一
语义 context 的成对标注。beta 使用原 Python binary64 0.1 的精确提升
3602879701896397/2^55，delta=1，完整净质量盒[-9/4,-1/4]。beta D<=1 时 F 保序、
平移等变，从而关于 infinity norm 为1-Lipschitz，支持机器端点残差外扩。

固定原 H 严格递增，故同一固定 profile 下 F 与 H^-1(F) 的 argmax 相同；本程序
只输出 F 单位的精确区间。H值差转译、真实额外费用、总体分布和新机器混合另需
对应桥接，不能由该经验最优自动获得。

## 3. validation 与 test 时序

只有 validation 的128个 y0/y1/A 送入 root V3 optimizer，调用恰1次，32轮搜索、
64位平方根外包。V3 原字11033 B / 4e780b9476a11f02c300b5aaa64cb29e95899c6934ddfa865f1f4b783073ace8。
随后 SELECTED_WEIGHT.json 完整写入、文件和父目录 fsync、回读 pin 相同，再从
该文件解出规范约分 w。此后才解码 test 的 Tensor 数值。

test 只调用独立 `evaluate_at` 三次：w=0、w=1、已保存 w。test 不调用 optimizer，
不重新选择权重。提前做 test 文件整字节 hash 是来源检查，未向 selector 提供
test 数值。原 validation/test 属 development heldout，不称从未参与开发的独立
总体确认。root 后续另有每模态约束任务，不在本次单一权重任务内悄然加入。

## 4. 生命周期与资源

准备任务只物化已审10源码，执行一次独立 binder，读取实际解释器/模块 initializer
与 pyvenv.cfg 的完整 pin，生成 RUN_FREEZE。它不 import Torch/NumPy，不调用数学
提取器。准备资源为CPU60/75秒、AS512MiB、FSIZE32MiB，H外层90秒。

真实提取：父与子分别具有CPU900/960秒、AS4GiB、FSIZE64MiB、FD128、CORE0，
同一单CPU affinity，nice至少15。worker alarm1200秒；parent监督1215秒，之后
最多10秒 kill/reap。H正常外层请求1260秒、CPUQuota100、MemoryMax2GiB、nice15。
AS是每进程虚拟地址上限，不替代H实际cgroup总RSS限制；本包不会从声明推断
已执行的资源隔离事实。Torch虚拟映射也可能在4GiB门拒绝；这是保留失败的有限
合同，不是保证完成的预测。

parent 仅在 Linux 单线程前置下使用 preexec PR_SET_PDEATHSIG(SIGKILL)，并复核
父PID；worker 实读 PR_GET_PDEATHSIG 与父PID。只有一次 Popen 尝试，未知启动
不能记为零启动；已取得且未确认终态的 child 走一次 killpg + wait。没有自动重试。

执行目录 create-only，开始前256MiB可用空间地板。源、解释器、manifest、binding
receipt、runtime initializer/pyvenv/provenance 的前后身份均保存；pipeline内还对
20原输入做 before/use/after 检查。解释器用 venv invocation 路径启动，整字节 pin
对应其真实目标二进制，不错误地用系统 Python 路径替代 venv。

runtime provenance 绑定原训练完整RUN_RECEIPT及相同2.9.1+cpu/2.3.5版本，另绑定
本次实际initializer与pyvenv.cfg。没有因此声称对所有Torch传递依赖重做整套源码
验证；`transitive_runtime_closure_revalidated` 保持 false。weights_only 是可信、
已完整 pin 的本次 torch.save 读取方式，不是恶意pickle沙箱。

## 5. 输出与失败范围

正常有6件执行原件：OWNER_START、WORKER.stdout.original、WORKER.stderr.original、
actual_v1/RESULT.json、actual_v1/output/SELECTED_WEIGHT.json、OWNER_RESULT。
RESULT 单件硬上限64MiB；SELECTED_WEIGHT≤4MiB；两个owner JSON各≤2MiB。
两原始流分别受子进程FSIZE64MiB约束，parent的接受帽各1MiB（不是共享1MiB）。
parent轮询不能保证在1MiB处精确停写，因此物理磁盘按两件各64MiB预留。
总新执行文件帽为200MiB，低于256MiB准入地板；他任务并发用盘仍可能导致失败。

结果没有分片重编码或省略字段：1个完整RESULT，64KiB固定只读分页最多1024页，
整件hash作为最终身份。selection最多64页，owner JSON各最多32页；实际通常更小。
采用精确十六进制Fraction编码；当前行/整数累加/导数/平方根见证/已完成返回均保留。
12档案本身按原 pin 留存，不在结果中重复每个成功Tensor的全部原始words。

数据提取和解码失败后，首错不被after检查或retention错误替换。RESULT写入失败
保留实际部分文件及外层有界摘要，整次不接受；未持久化的内存尾部不能声称存在。
冻结/解释器/源码准入在 checked writer 可用之前失败时，只有正常H完整双流摘要
和已有文件能保全，不伪称生成了 RESULT。观察到的late signal导致非零退出；
不声称报告持久化与进程退出是一个绝对原子事件。

## 6. 已完成与待执行

stdlib31 是已实际完成的新局部功能资格：31进入，18正常返回，13精确拒绝，23谓词
PASS，9源码/解释器前后相同。完整216580B checkpoint blob
63ac24f5a163a52216181420fe8fde2ac7af44b8 保留结果与所有夹具原字。

三 owner 和准备源码只做静态语法核对，未以额外合成Torch菜单作为准入条件。
本次真实12件首次读取承担实际codec兼容性观察；失败须原样停止并报告。
这次没有模型恢复、forward/backward、优化器训练步、provider调用或原科学重放。
