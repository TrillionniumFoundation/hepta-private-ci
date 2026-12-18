# TT actual-q：唯一确定性 host 求值入口

首次执行前候选。core 两源及 API 已获独立静审 `53135f19ba158a0718d64666396e304b8b93bc84`；数学证明独审 `a88d5b44c2585275a83a23ddae9a69dc9cf97b7b`。本页、runner 和 staging 只做 Node 字节/逆差核验，未 AST/import Python、计算 exp/LP/CDF/corners 或调用 H/native。root 为唯一实际执行者。

## 1. 固定范围

同一17份原件（16 prompt+原coarse result，5,202,602字节），同一16×9×8 TT状态，160行/168九概率LP、2,304个host角点请求。core/teacher/费用/网格/尾项合同不变。全部原训练结果与旧inconclusive、joint失败和修复运行分开保留。

root 首次只求完整 Q 和 host requests 原件；native_calls=0。之后才能将这些原字节产生的请求交既有原生selector，保存新ABI/whole-word结果；不重跑旧830病例，不改selector源码，也不把原门通过冒充新数据已运行。

## 2. 源与 staging

新 TASK：`/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-tt-action-values-20261217-v1`。所有创建为create-only。使用root正常文本创建接口传三bundle、incoming/manifest.json与stage_sources.py；不得因出现锁文件而删除锁、放宽exact namespace或覆盖已用TASK。

runner `d52280318183a17b0837670fe45b9db8e384f5e0`（593行/32,383字节），SHA256 `45b8c6d9d93112f901b2d339f11d9513f1676c60daf3b76c2d4914c59a389e6d`。

stager `46e8c1f853e4255b88f49fceb41978b6397bfd6e`（167行/7,595字节），SHA256 `36bff5d49fadbd536ac9d8f494a0f4554ac5ce306b2d48d4ea853be5092abe1a`。

执行manifest `b68b3bc2fe763a9e14c1ec5e01a5bfaf7f9eb66c`，SHA256 `dd074629c1e481196c722cbfc2d90c79475d09f8a87c1cf603db36aa5732c684`。11源共121,504字节；不是只核常量pin，实际同次bytes必须匹配后才compile。

三bundle分别为 `065a07d2a413f0647e2b9f8b1940bbdeda4d5a76`（65,083字节）、`d020742c99fa17880b7b1c17cc50da29995d7a52`（63,182）、`a80d5025fc601f820eae6b3880a1f4a42ccfdbce`（34,645）。每份原字节都<=64KiB，不改排版或换行。

static prelaunch上界425,032 < 589,824字节，余164,792。成功stage receipt的静态长度上界3,718字节（未知时间数值以96字符占位保守估），预留8KiB。协议、独审及外部provider日志留TASK外；不自动将额外文件加入incoming或staged。

## 3. 复用已执行的资源合同

runner由实际通过的TTT源 `6bd3e693413a61957c0cc7bff54def3a88d7dfb5` 窄改15块；stager由实际1D源窄改6块。Node静态逆替换均逐字恢复旧源。资源函数、snapshot/source-after、wait4、leader退出后group检查、cleanup、RSS与末尾publication控制流没有变。

- 固定 `/usr/bin/python3`、Mac Python3.9.6、`-I`、optimization0；child另有`-B`。
- staging自身10秒；数学父whole-phase60秒，原输入读/hash、import、全部计算、序列化、fsync及最终receipt/stdout均在该成功期限内。
- child RLIMIT_CPU soft/hard30/31，CORE0、nice15。所有常用线程环境变量为1；纯标准库，不声称Mac affinity。
- 父子各自RSS峰值之和<=256MiB作为观察验收，不冒充AS或cgroup硬限。
- 父保持自己的START+60权威；传remaining duration，child在自身clock重建局部deadline。不得用跨进程绝对monotonic值比较。
- leader退出后仍检查owned进程组；残留即失败、SIGKILL，并共享最多2秒清理验收。失败不自动重启。

17原输入snapshot单列保留；除此整个新TASK共2MiB上限，含incoming、源码、源码snapshot、日志、结果、inventory及receipt。单日志64KiB、单JSON64KiB。child沿旧门为完整payload与最后metadata预留；core的prompt+result也受1MiB上限。任何容量失败保原件，不增cap或删state。

## 4. 正常调用

```text
/usr/bin/python3 -I TASK/stage_sources.py --manifest-sha256 dd074629c1e481196c722cbfc2d90c79475d09f8a87c1cf603db36aa5732c684 --stager-sha256 36bff5d49fadbd536ac9d8f494a0f4554ac5ce306b2d48d4ea853be5092abe1a
/usr/bin/python3 -I TASK/staged/bounded_runner.py --manifest-sha256 dd074629c1e481196c722cbfc2d90c79475d09f8a87c1cf603db36aa5732c684 --runner-sha256 45b8c6d9d93112f901b2d339f11d9513f1676c60daf3b76c2d4914c59a389e6d
```

TASK替换为上面固定绝对目录，不能把字符串TASK作为运行路径。父调用一次child，后者只调用一次produce；不得预试入口来估输出尺寸。

## 5. 原件与结果验收

七个模块按源码manifest顺序同bytes加载。新CDF、KernelRow构造、旧frozen_cases三类入口均设失败guard，成功要求三个尝试计数都为0。实际positive_row与elementary exp/ln是允许的计算，不伪称零数值工作。

父子各自校验全部1152state的顺序、同状态budget/mask、完整count probability rows、M同量交集、q catalog精确向外整数、覆盖旧count的reuse规则，以及全部2,304个(N,D,mask,packed)。这个独立整数reference用排序后的k=0..4前缀公式；core用16个corner枚举。每次validation明确计2,304次prefix检查；两侧共4,608次，既不重复q LP也不重新算tau的log。

成功报告只给真实q区间、host请求以及tau_upper范围，accepted始终false。stdout提供简短范围便利读取；最终以16原prompt记录、result、source/input前后身份、child receipt、parent receipt、stdout/stderr及完整inventory为证据。所有state的actual native whole-word比较留给下一段同数据接线。

本次无法证明F64采样程序与理想law相同、shared85能共同表达所有局部分布、全状态最优或自然任务质量；原已审source/proof明确保留这些边界。
