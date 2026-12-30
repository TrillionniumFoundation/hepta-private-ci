# 固定历史结果驱动原生恢复：执行前协议

## 这一次验证什么

本包准备一项受控历史评估回放：同一个已冻结的 child、同一个 `39f85685…8a68` 无保护直接解，以及已完成的三行完整 CPU PRICE 结果。没有重新拟合、重新前向、新样本或新标签。质量结果在设计前已知：原顺序的 child 和候选均为 0/3。

待根审查并授权执行后，隔离 harness 将调用原 Rust `weight_artifact_patch`，核验**本次返回的真实工件**，调用已资格通过的 HIA 分组 argmax ELF，随后只在 HIA 决策的低 8 位为 0 且状态格式有效时调用真实 `weight_artifact_restore`。它验证决策和恢复之间的条件接线，不将这三个已见结果计为新科学评估，也不主张模型质量有所提升。

本协议落盘时，新增源码只有静态 AST 语法检查，没有执行。x230 新任务目录尚未部署，新增 native patch、HIA ABI 和 restore 调用均为 0。原 9,489 次 HIA 数值资格和旧无条件工件恢复实验保持原字节，不重跑、不改名。

## 冻结输入及信任边界

`PROTOCOL.json` 逐文件绑定本包五份执行源码以及 14 个输入文件的完整 SHA-256 和长度。输入包括 9,988 字节 child、原 768 条精确字节编辑模板、原生工具目录、原 HIA 源/driver/协议/构建回执/资格结果/object/ELF，以及既有 CPU 结果/协议/执行回执和既有 fixture。

模型绑定为：child `94a8a227…ee0` → 候选 `39f85685…8a68`；CPU 结果为 `ec608408…78bf`；HIA ELF 为 `33729b78…73bb`。基线是当前 child，不是历史 parent `52adec4b…7a73`。脚本逐项核对 CPU 协议中的 adapter 配置、结果状态和原执行计数、fixture 的来源 SHA、原顺序 `[0,15,31]`、标签 `[3,3,1]`、七个连续有效候选及每个 F32 logit 的原始位表示。

SHA 与公开回执提供本次受控来源绑定；本实验没有实现可信外部执行证明、签名认证、任意第三方回执导入或 MCP 原生质量路由。HIA 的状态标签只校验格式和计数，不能认证历史。已有资格中的“合法格式伪造历史可通过”限制完整保留。

## 现有运行时与资源

只使用原 x230 Linux x86-64 Rust binary `ac9ff767…0664`，source commit `2d6af0fc259986e2a048c1fc783b800fe987805f`，以及未改变的既有 config `8aacd687…4134`。新任务目录在该 config 已允许的 workspace 内；不改 roots、state_dir、policy、并发 owner 或现有服务。

执行前需检查同 config 是否已有进程；若有则停止此支。启动后核 `/proc/<本次 pid>/exe` 的完整 SHA，再检查并发进程；剩余竞态由原运行时 owner lock 判定。既有 owner 不会被终止或清除。这里只有一个独立 stdio 会话，使用 initialize、initialized、tools/list 和两种已经实现的工件工具。

固定外层限制为 512 MiB、CPU quota 100%、nice 10、180 秒；进程解析 `/proc/self/cgroup` 来确认其自身 cgroup。脚本将自身与后续子进程 affinity 限为一个现有允许 CPU；不扩大资源。每次 RPC 最多 60 秒，内部 150 秒 alarm 留出本进程正常 EOF 和失败清理时间。core dump 禁止，单文件写入限 16 MiB。调用之前检查 ELF64、ET_DYN、x86-64、little endian、LP64、五个导出与唯一 `abort` 导入；动态加载不等于重新编译或完整数值再资格。

所有任务文件保持 task/input/output 目录 0700、普通文件 0600。Python 以 `-I` 运行；bootstrap 在导入本包 helper 前验证五份源码字节。输入单文件不超过 1 MiB、合计不超过 2 MiB；没有 644 MB base 或 encoder 依赖。

## 唯一执行顺序

1. 创建本任务的唯一 output 目录及逐条 fsync 的事件日志。output 已存在即拒绝再次运行。同一外层幂等 key 不会被更换为绕过重跑限制。
2. 验证全部输入、source/config/binary 及历史身份链。只在内存中检查原编辑模板：`model.scorer.3.A`、F32 `[1,768]`、文件绝对字节区间 `[6912,9984)`、原 768 个索引和精确旧/新字节。模板仅把 source path 换成新目录内同 SHA 的 child；不写 Python 生成的候选。
3. 加载原合格 ELF，不调用任何 HIA ABI。启动原 binary 的 stdio 会话并确认两项工具的完整 schema 与原工具目录相同。
4. 只调用一次 native patch。保留完整私有 RPC 回执，使用其**实际返回的 artifact_id、artifact_path、manifest_path**。要求路径属于原 configured state store、实际文件为私有单链接普通文件、完整 SHA 和 9,988 字节正确、768 个新元素正确且 A3 之外逐字节不变。若运行时 idempotent reuse，保留真实 `reused` 值，不宣称新建工件。
5. 候选核验通过后，执行固定 15 次 HIA 外部 ABI：2 次 group_begin、6 次 row_first、6 次 group_add、1 次 quality_decide；七候选不调用 row_finish。输入就是原 fixture，禁止额外 synthetic case 或模型前向。每次调用前后写入持久事件。
6. 先保存原始决策 word，再按 `status = word & 255` 分支。有效 status 0 才进入 restore 分支；status 1 保留为已知 fixture 的非预期接受，且既不激活也不恢复；status 2、非法状态或 ABI 失败不自动恢复。
7. status 0 分支把**本次 patch 的真实 ID**交给 native restore。核其真实新工件与源 child 的全部 9,988 字节相同，source/candidate 均未改。完成后才核已知应得决策 `0000000703000000`：before=0、after=0、rows=3、classes=7、status=0。Python 不用这个预期值替代实际决策选择恢复分支。
8. 仅关闭本次 stdio 的 stdin，要求原进程由正常 EOF 以 exit 0 结束。重新核所有输入、五份源码、binary/config 的 SHA、inode、owner、mode，以及同 config 无残留进程和资源门。结果状态通过只说明这一次受控接线符合协议。

## 失败和部分效果

任何错误均保留，不调整标签、数据、候选、ELF、预算、依赖或判定阈值，也不自动重试。patch/restore 请求一旦登记分发，若超时、断连或回执不能持久保存，记为 `UNKNOWN_PARTIAL_EFFECT`；不凭旧 artifact ID 猜测本次结果，不生成新幂等 key，不调用无条件 restore。

`finally` 只负责关闭本次 stdio、记录资源和输入身份，里面没有 restore。正常 EOF 失败时仅可对本脚本创建的进程组发送 TERM/KILL，并将这次执行标为失败；不能称为正常 EOF，不能触碰其他 owner。若 ELF trap、OOM、外层超时或异常发生在结果 JSON 写出前，保留外层 durable 终态、stderr 和最后 fsync 事件；缺少 JSON 不算成功，也不进行恢复重试。

Rust receipt 原有 `behavior_evaluated=false`、`production_eligible=false`、`source_modified=false` 保持原样。本包另附历史 HIA 决策，不篡改 Rust receipt 的语义。没有 active pointer、生产激活、持仓操作、订单行为或生产 crash recovery 验证。暂存工件与恢复工件仍是隔离研究产物。

## 审查和交付

公开包只含源码、协议、去敏的结果/事件和逐文件 manifest。完整权重、768 条请求字节及带真实私有工件路径的原始 RPC 回执保留在任务私有目录；公开结果引用其长度与 SHA，并保留实际 artifact ID 与 `reused`，不发布原始权重。源/协议需根审查通过后才能部署执行。这个独立包不覆盖旧 116 臂、完整 CPU 前向、HIA 资格或旧 native 工件链。
