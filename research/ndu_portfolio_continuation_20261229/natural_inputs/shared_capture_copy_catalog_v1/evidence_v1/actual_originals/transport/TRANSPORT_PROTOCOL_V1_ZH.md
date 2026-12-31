# Copy15 V2 独立 ROG 运输协议 V1

## 冻结与执行权限

本包装仅组装已通过 ROOT 总源码门的133件 Copy15 V2 科学源码。SOURCE_FREEZE_V2 为57eb3ed6…；不导入模型、native或独立Decimal参考，不更改科学协议、阈值、种子与样本。新执行必须等 ROOT 具体 final RUN gate；source-only builder 及旧输入manifest内的历史授权标志均不构成本轮执行许可。

原35输入共25,458,304B，与原 ACTUAL_INPUTS.json（6023B/a01ae7bc…）逐字复制。原schema、selector_generation与authorization flag均保留为先前事实；不为Copy15改写这些标签。原23,738,064B stochastic有限核 ELF 保持原字节和执行权限，不strip/重编译/拆分。完整输入before/after都核对。

## 环境与资源

独立ROG操作系统进程使用已存在Torch解释器，科学入口自己断言Python3.12.3、Torch2.9.1+cpu/CUDA None、单affinity/Torch1/interop1。外包装单affinity、AS soft/hard16GiB、FSIZE256MiB；实际cgroup memory.max必须2GiB且包含自身PID，cpu.max必须正数quota等于period（100%）。请求参数不充当观察证据。

科学full内部540秒，完整科学进程树600秒；原8ab67a16…专属subreaper不变，supervisor正常或失败都确认ECHILD后才读取/哈希结果与复制公开证据。监督等待625秒，逾时TERM及有限等待；若没有可信ECHILD，保留错误原件但禁止结果收取，不标清静。H外层900秒/CPU100%/memory2GiB/nice10。运行使用唯一stable key、新actual目录；目录已存在时只核对原身份，不自动重跑。

现有普通Colab CPU600的16输入/8MiB总/4MiB单件、AS-only、600秒外层与本固定任务不相容；已存实际合同与2.14环境范围列在PROFILE_COMPATIBILITY。这里没有新provider拒绝或readiness结论，不接触独立UNKNOWN的metric请求。

## 唯一科学入口和失败

RUN_COPY只调用qualify_copy.py --mode full一次。原full负责所有常规、charged failure、77/78两次crash恢复、后验数值核验和seal后的独立scorer。不能在wrapper补跑子模式。最多16 native尝试（15成功加收费失败）、101 NN、2538后验根是预声明上限，不是先写的实际计数；真实费用/失败未知W与U由原结果报告。

保留原stdout/stderr直写文件；监督launch attempt后科学状态为unknown，只有可靠回执能确认实际开始。成功要求supervisor exit0、supervision.passed、scientific exit0、原QUAL passed、源/输入不变和含自身manifest的真实容量均通过。失败不能仅因能归档改标科学成功。预期exit77/78缺正常SOURCE_AFTER/ENTRY终态合法，收取不要求失败路径存在成功文件。

## 原件保留与公开边界

保留actual与独立bundle的全部普通文件，未知路径默认私有。公开仅source/transport固定文件、顶层科学JSON/日志、十条固定常规路径和recovery的直接元数据、固定native文件、guard观察JSON与三位admission/monitor记录。正则规则限定目录、文件名及扩展名；禁止全树任意JSON公开。recovery/fresh_inputs、任何SQLite/sidecar、EMISSIONS.f32、Tensor、全量变异.input、所有private_inputs都留私有。

retention先记录每个原文件SHA，再对允许项逐字复制；RETENTION_MANIFEST列实际完整集合。INCLUSIVE_CAPACITY包括actual、bundle、全部public duplicate、RUN_RECEIPT、manifest和自身真实字节。限制8192文件/每件256MiB/合计1GiB，是本ROG保留合同，整体存储上限只在实际收尾验收，不冒称文件系统总quota或云合同。未来单独H回执尚不在此快照，必须另外说明。超限或复制失败保留原件，不删数据或触发科学重试。

## 审阅限定必须继续保留

随包携带独立REVIEW_LIMITATIONS_V1.md原字节。恢复RESULT的host_whole_case_seconds仅最后fresh close片段；三个child receipt之和仍不含父协调/复制，整树运输计时另列。科学simple finally保持primary异常，但并非所有secondary清理错误都落盘；只有q_processes.launch负责的retention_errors有更强逐项记录。包装不扩大这些原科学源码承诺。

## 源历史与验证

保留原selector八件运输源码、精确diff与来源身份，不修改已执行原包。只做标准库AST/身份/构包检查，原subreaper夹具不重复。待ROOT完整审新运输和具体RUN/argv后再执行一次；当前没有Copy15实际结果。
