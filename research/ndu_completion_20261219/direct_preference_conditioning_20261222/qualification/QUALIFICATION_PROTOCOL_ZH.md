# Direct preference conditioning 资格执行合同 V1

这是 SOURCE ONLY 候选，尚未导入或执行。设计六件固定发布 `eb6228b9bd14f0719152f0f223178d1902f659a7`，`research/ndu_completion_20261219/direct_preference_conditioning_20261222/design_v1`。旧 131 程序与实际 876 比较原件保持不变；本协议不能代替新源码的真实出版收据或执行授权。

## 科学范围与派生源

独立 `preference_portfolio.py` 子类增加 actor.preference[3]，134 参数；父类 parameters 的动态模板调用合法校验此额外参数。前向仅用调用副本偏置 b_eff=b+v*u0，再调用原 forward 一次；数值顺序为 W@f+(b+v*u0)。零 v 保留原 b 字节。原 FormationForward / owner / configuration 保留，返回的参数快照恢复原 134 项；原 reverse 从新概率完成所有旧链，之后加入 grad_v=u0*logits_bar 及 u0_bar 的 v·logits_bar，零 v 不截断新参数梯度。

三形成模块和五上游完整原字节沿用，未复制修改 body / formation。`qualification_records.py` 为已通过旧资格的原字节复制；`preference_gradients.py` 只把旧数组坐标门 136 改为 139（另有 u0）。`preference_checks.py` 沿用原三路线标量重建，参数数改 134，增加折叠偏置 / 新概率 / 两条梯度链的检查，删除旧 beta0 重跑函数。派生差异保留在独立 source_review；没有调用旧 DynamicPortfolio 来生成新参照。

三个固定 (x,u0)、双 h、差分和对照容差与已发布设计一致。非零主资格 v=[0.12,−0.08,−0.04]。840 坐标比较覆盖全部 134 参数 + 5 输入 + u0；54 状态方向比较保留三 cell 的 boundary / active / refractory 方向，合计 894。每例先完整解析 reverse，随后才做该例扰动，finally 恢复参数 / 输入 / 初态原字节。内部 J 与固定 0.5 外部 G / 同费外部回报分列，不设新策略改善通过门。

三个零 v 对照只读取原 base_0/1/2 JSON+NPZ，np.load 禁 pickle，完整数组名称 / shape / dtype 核对。全部共同树字段递归比较；owner 本就未进入旧保存树，唯一替换的配置叶是 trace.configuration[0][0] 的明确 profile 字符串。其余 configuration 数值仍比较。仅允许声明的新 actor.preference、新直接 u0 字段和 conditioning work 键；共享参数数组须逐字节相同，其它浮点科研值按原固定对照容差。新增 v 梯度对旧保存 logits_cotangent*u0 检查，不错误要求全零。

四次同 x0、u0=±0.35 前向分别覆盖零 v 与非零 v；检查根 feature 相同、零 v 概率别名、非零 v 的三个 log-odds 差与实际概率改变。另一次共同 v+0.125 平移检查概率 / 路线结果数值不变和共同方向导数为零。这个受限策略类仍不是完整物理状态策略。

固定完成计数：1799 forward、6 reverse、5397 body 步；840+54 差分、3 结构例、3 保存原件零 v 对照、4 alias forward、1 shift forward。额外 require 数单独记录；初始化、controller / population 正反求解及新参数乘加观察另列。优化与训练更新均为 0。门槛不按实际结果修订，失败不换案例或自动重跑。

## 来源、旧终态及导入门

新 SOURCE_FREEZE.json 与 qualify.py 同目录，schema `hepta.ndu.direct-preference.qualification-freeze.v1`。包含 adapter 一文件、qualification 七文件、原 base_core 五文件、原 upstream 五文件、runtime、prior_run_manifest、prior_execution_manifest。所有成员记录精确 bytes / SHA-256；各目录闭合且无 symlink / 特殊文件。新输出不得与源码、旧运行或旧执行证据根相交。

原 freeze 必须逐字为 SHA `302f25be042802f833d86d1925f394761fcd485556da4d4b9ad348aa96c1afb6`；新 base_core / upstream / runtime 与其相等。原 source publication 固定 `d66676eb5f533825e0225a8fcf4ea39f3bf45d77`。原 run / execution 清单先按新 freeze 固定 SHA 核对，再检查全部成员首末相同；这包括原 35 个运行文件、嵌套科学清单和真实工具回包，而非只读汇总数。

旧 ACTUAL_EXIT_RECEIPT 必须与原 H terminal/read 的指定 job、成功状态、exit 0、未超时 / 未取消、完整持久确认相符。两流从 offset 0 到 EOF，原 bytes_hex 与保存日志逐字相同；终态无截断 / 同步错误。旧 outer 真实 Popen.wait=kernel 0、无错误 / 日志失败、最终 ECHILD / observed=[]，原 science 876 范围、两层来源和首末身份均核对。此门不会启动旧作业。

新真实出版收据 schema `hepta.ndu.direct-preference.publication.v1`，要求 commit=observed_commit=CLI publication、source_freeze_sha256 相符、全部 content / Git blob 精确回读、actual_ref_exit_code=0；其完整字节由外部 SHA 固定。任何科学模块 import 之前先核这一收据及全部来源。轻量 verifier 本身先被入口逐字核对才导入，不加载科学包。

运行继续固定原实际 CPython 3.14.4 及三包 NumPy 2.3.5 / SciPy 1.16.3 / mpmath 1.3.0 的入口身份，并实际逐路径 / 版本核对；该范围不冒称完整二进制 ABI 闭包。-I -B、非 optimize、外部新空 pycache，OPENBLAS_NUM_THREADS / OMP_NUM_THREADS / MKL_NUM_THREADS 均 1。导入后再次核所有预期模块和包的实际 __file__，拒绝同名遮蔽。

## 日志、时间与失败

JSONL 每记录 flush/fsync，错误锁存。保存全部主解析数组、FD 端点值与 work、方向、零 v / alias / shift trace、初末参数及来源身份。首次异常保留完整 traceback；无法创建内部 RESULT 的早期失败只能由真实外层日志和退出说明，不能补造内部成功。

600 秒内部预算从 main 开始，覆盖身份、导入、科学比较、末次身份与日志关闭，并在形成 RESULT 之前作最终时限检查。任何阻塞 native 操作仍不是可抢占的 Python 合作式调用；另由已审 Owner 使用 650 秒等待和 H 720 秒总界。最终 RESULT / MANIFEST 写盘受外层总界约束，main 计时不含进程启动 / 顶层 stdlib 导入，不是推理 latency。

失败和日志失败都使 passed=false / exit 1，不启动训练。通过必须同时具有新内部完整统计、Popen.wait / Owner ECHILD、外部 H 真实成功终态及完整双流；内部布尔值不能代替实际 OS 退出。后继六 fit 训练另需源码和固定计划审阅发布，本程序无优化器或科学子进程。
