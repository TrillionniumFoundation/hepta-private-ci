# WeightCode SCAN 单次复现外层草案 v3

## 身份与状态

本目录是新外层源码，不是一次执行。Root 独占唯一科学派发；science_key、execution_id、输入/运行时冻结和实际源审均待绑定。三个 JSON 模板的许可为 false。没有执行本目录 worker/supervisor、官方程序、模型或优化器；不重派任何先前 UNKNOWN 身份。

固定官方源 Gen-Verse/Weight-Intelligence@401fe225f9553156a6f34bfa723dc965ee33a096；HF Boom5426/WeightCode@4c27541829737b8a4c438634d12792043409706d。固定程序 b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320，forward ea46799a4674ee314adccd652eb8417604347d4ec8fd4f4ca55ba70113a897f0，父 canonical 9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc，子 canonical 6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0，测试 canonical 32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a。canonical 张量身份不等于 NPZ 容器字节。

## 执行路径及明确差异

此方案不是调用原 CLI 的记录。它使用未修改的官方 load_instance、test_rows、scan_experience、replay_session、scan_readout_arrays、save_params，按原顺序执行；不重写 update、forward、分割、patch、评分算法。选择模块路径是为了计数宿主前向、保存实际子 checkpoint、核父内存参数及既有原始文件完整性。区别只有：
1. 跳过官方下载函数，直接使用实际冻结的已有 HF 和 SCAN 根；所有输入先逐字 SHA 核对。
2. instance.forward 被透明计数函数包裹，参数对象、输入数组、返回数组原样传递；无额外模型调用。原程序子进程仍由原 replay_session/run_update/driver 调用原 forward.py。
3. 增加每次宿主前向 intent/return 的 fsync 记录，及父 canonical 在 replay/readout 后的核对。
4. 子 canonical 不匹配时提前失败，避免继续消费测试；原 CLI 在这种失败情形仍可能评测试后再返回1。
5. 用原 save_params 多保存一份子 NPZ并核 canonical；这是输出 I/O。
6. 明确全流程外层预算、资源和失败回收；原官方 update 的300秒、8GiB AS、4线程保持。

程序内部10个 forward 未插入运行时 hook。只有实际 unchanged replay 成功返回，结合冻结输入和完整程序源码无早返的控制流，才能确认它们全部完成；失败时不得填10。该证据类别与宿主的逐调用事件账分列。不得把此方案写成“所有20次均有独立运行时hook”。

## 确切成功计数

官方程序生成完整20910个语法命令。jump-free为13203；含jump且非裸jump为7706，按原顺序 [::8] 为964。这些公开语法输入覆盖测试输入空间，不能声称测试输入从未暴露。

程序内部顺序：旧经验64行一次；替换primitive参考964行一次；仅embedding改为centroid的probe964行一次；13203个old命令按2048分7次（6×2048+915）。共10 forward、15195行。forward固定CHUNK512，因此其内部chunk为1+2+2+6×4+2=31。

宿主经验1+64行两次；父/子各2568新+1000旧，batch1024，共8次测试前向。宿主共10 forward、7201行、18 chunk。成功总计20 forward、22396行、49 chunk。chunk是已审固定循环的控制流计数，不是另加hook。实际宿主序列必须逐批与冻结列表完全相等。

一个最终程序/一次 replay/一次官方 patch。模型参数状态实际包括base、程序内部centroid-embedding probe、最终child，不得把它说成只有两个状态被消费。更新三类张量行，最终改变257个F32值/803975参数。原式 mean/min/percentile 都保留；看似只为诊断的前向也不删掉。没有梯度/优化器或新LLM调用，但bias由全old语法输入的模型输出校准；不能写成没有推理成本或没有任何数据依赖。

## 标签与科学边界

experience为原1条primitive和64条old。程序读取y_old，计算并打印label-conditioned identity统计；最终bias使用模型自身在13203个无jump命令上的margin floor。程序不读gold测试标签，不读文件或网络，也无额外进程；它仍使用公开完整语法。无新holdout、无现场GPT综合、无原教师搜索复现。来源中的原始训练/选择成本不归零。

原程序floor仅针对原winner属于W/L/R的OUT位置。它不提供所有turn/END位置的统一证明，也没有替代F32舍入/测试。成功只主张原固定测试集复现、原child identity和统计，不宣称全语法/新市场数据能力已证明。

默认UnisolatedRunner仍不隔离文件系统/网络。这里的“无新网络/额外数据读”来自实际完整固定程序及执行路径源审，不是通用恶意代码sandbox。官方可导入源与全部本任务数据须在actual input freeze中闭合；运行环境只主张已绑定解释器/版本及原92个关键运行库文件，不主张完整stdlib/所有加载库闭包。不得读取或复制旧绑定中的Pocket copied_outputs张量/标签；原driver的-I -u参数保持，不能声称对子进程新加了-B。

## 资源及进程所有权

计划：四CPU cgroup（cpu.max quota==4×period）；memory.max由Root预选2GiB或4GiB并绑定实际观察，禁止运行时自动退档；成功600秒；同一绝对604秒硬清理；provider外限605秒覆盖Python启动。cgroup cpu.stat增量≤2400 CPU秒，若同组有其他成员则是保守上界，非仅本worker的独占CPU测量。worker RLIMIT_CPU2400/2401、AS8GiB；supervisor20/21和AS256MiB。fork前仅保留足够hard ceiling，fork后收紧supervisor，不提升worker继承限制。线程4与原程序runner一致，4线程不替代实际4CPU cgroup约束。若actual环境不满足，应停在metadata阶段；不悄改或绕过资源配置。

唯一Popen启动一个worker。原ProgramRunner另建其程序进程组，故supervisor设Linux child subreaper；保持worker WNOWAIT身份到最终PGID kill/reap，失败时以pidfd清理其收养的直属后代。只读取/发信号给此专用supervisor自己的子进程，不扫描其他任务。不复用进程ID、lease或UNKNOWN作业。正常成功要求没有遗留收养进程。Popen异常也只清理这次唯一attempt留下的直属子进程。

stdout/stderr在child清理和最终fsync后再核每份≤1MiB；官方内部程序日志仍有原256MiB单文件limit，完整输出包另受64MiB/4096文件总上限。成功与失败都保留原字日志、计数和终态；failure计数按已完成下界/未知分列，不填计划数冒实际。

## 成功门与交付

成功必须同时满足：真实root/provider exit0；supervisor exit0且终端fsync后预算仍过；worker exit0且reaped、无遗留进程；全部源/输入前后原字相同；父canonical前后相同；child/test/experience身份；宿主10批/7201行；程序完整返回；803975/257；官方新旧指标和matches_paper。仅OWNER_TERMINAL中的completed不足，必须有其后外部实际退出回执。

输出有FORWARD_EVENTS、原replay driver/patch/log文件、实际child.npz、RESULT、WORKER_TERMINAL、OWNER_INTENT/START、stdout/stderr、ARTIFACT_MANIFEST及OWNER_TERMINAL。manifest明确排除自身和后写终态。Root后置H工具原对象单列，能力值保持private，不能悄改原manifest。

任何既有execution_root拒绝。无自动fallback、重试、恢复或再次评测。实际环境/冻结/独审未齐时，代码不会派发worker。当前仅草案，最终独立源码审查和Root唯一admission后才能运行。

## 前序准备成本：只保留已报告的区间

本 worker 只消费已有冻结下载，不重复网络请求。准备成本采用 `hepta.weightcode.scan.preparation-costs.v2`，强制 `coverage=reported_measurements_only`、`cost_ledger_closed=false`、`end_to_end_total=null`。这不是完整准备账，也不对不同区间相加推断端到端总成本。

Root 已读原下载回执：其字段是 `elapsed_seconds_before_final_fsync=70.484715544`。这是原生产者计时起点至最终 fsync 前的已报告前缀，必须记为 `elapsed_kind=prefix`、`measurement_end=before_final_fsync`；最终 fsync、尾部发布和未覆盖的准备阶段保留在 `unmeasured`。本文引用 Root 观察，不以本草案替代原回执 SHA/长度绑定；新成本条目须由 Root 填入真实原件身份。

每个条目只允许明确的 phase、elapsed_s、elapsed_kind、measurement_start/end、原件 bytes/SHA、source_elapsed_field 和固定 basis。测量类型为：

- `prefix`：末点只能是 before_final_fsync、before_phase_end 或 last_reported_progress；同一 phase 必须另列 after_reported_prefix_to_phase_end 的未测尾部。
- `full_interval`：只能描述有原回执支持的明确起止区间，末点是 after_final_fsync 或 external_process_return；不得消费名称含 before 的前缀字段。完整区间不等于整个准备流程，也不自动包含 Python 启动、其他下载或并行任务。
- 不提供总计字段的自动补值；全准备流程必须继续列为 unmeasured。区间可能重叠或留空，不能直接相加。

成本文件是安全投影，只保存字段名、数量和原字哈希，不复制含 launch capability 的原工具对象。RESULT 原样复制这个已经验证的局部记录，并与本次重放成本分列。新的科学/进程回执不回填旧未测时间。

v3 相对 v2 只改共同模块的准备成本验证、本文成本段和新增默认未完成的成本模板；worker、supervisor、官方 update/forward、成功计数及资源预算原字不变。旧两个版本及 v1 的仅 AST 元数据回执保留；本 v3 尚未在本地解析/导入/执行，不能借旧回执冒称新源码已 compile。
