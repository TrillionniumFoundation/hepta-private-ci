# Pocket72 完整前向资格：v1 与 v2 均未进入模型

**当前完整前向资格仍未闭合。** v1 被安装包元数据的文件权限前置条件阻断；经固定五路径的最小合同修订后，v2 通过该项检查，但被原有 8 GiB 可用内存守卫拒绝。两次事件全部保留为失败，实际 encoder、PRICE、ACT 前向次数均为 0。本报告不提供新的准确率、参数修复或模型能力增益结论。

## 固定科学问题与未改变的边界

计划使用原 saved72 开发 capture 的第 0、15、31 行，每行两次完整前向，共最多六次。每行直接重用五个原始 token / mask / marker 输入张量，比较七个保存接口，并记录 encoder CLS/marker 和 scorer 归一化前两个新增接口。没有重新分词、warmup、优化器、权重编辑或标签输入。三行选择在本轮执行前冻结，未使用已曝光 480 或新 WATCH226 来选参。

这一计划要区分真正 encoder 前向与之前的缓存尾部重放，并为后续共享 scorer / encoder 机制诊断提供同版本基线。即使六次全部完成，三个开发样本的 NOOP 结果也不能充当总体能力评估。原 552 尾部重放的失败不受本轮改变。

## 两个独立失败与一次只读调查

| 事件 | 唯一 H job | 原终态 | 实际阻断 |
|---|---|---|---|
| full-forward v1 | `1a29c8938a8-d253-8765` | failed / exit 1 | 五个已安装 METADATA 使用通用私有文件权限合同，首先触发 `PINNED_FILE_OWNER_MODE` |
| metadata modes 调查 | `1a29c8d5ddf-d253-87d2` | succeeded / exit 0 | 只读五文件身份及完整哈希；全部是 0664、uid/gid 1000、nlink 1，原长度/SHA 不变 |
| full-forward v2 | `1a29c96deaa-d253-88d0` | failed / exit 1 | 原守卫 `HOST_AVAILABLE_MEMORY_BELOW_8GIB` |

三个终态均已核对 durable、完整 stdout/stderr、同步状态和原请求身份；无超时、取消、截断或自动重试。v1 发生在资源准入之前，不能归为内存失败；v2 才实际观察到本次内存拒绝。

v2 的冻结协议为 13,406 B，SHA256 `7eec1b149a225b922b99c6cdb073b9f2bc5f6ba3302262df6c264282c3f430a6`。冻结操作只替换 status 原字，Python 验证所有其他值完全不变；大于 2^53 的 inode 时间戳未经过 JavaScript 数值再序列化。

专用函数仅接受源码固定的五个 METADATA 绝对路径，要求观测到的完整 stat、恰为 0664、uid/gid 1000、nlink 1、原长度与 SHA，以及读取前后 fd/path 身份一致。原 `read_bound`、原 guard、模型/private input 规则保持原字；没有 chmod。这里验证的是安装元数据身份，不是对整个 wheel 或浮点后端的完整身份证明。

## v2 的真实资源拒绝

原 `ADMISSION_BEFORE_LEASE.json` 为 852 B，SHA256 `e088a56dcf6727dc14e611389ebb563660b963620c81e4ae21466fb7610c8dc0`。其中：

- MemAvailable = **7,369,961,472 B**；最低值 = **8,589,934,592 B**；不足 **1,219,973,120 B**。
- 唯一 reasons 项是 `HOST_AVAILABLE_MEMORY_BELOW_8GIB`。
- full-memory PSI avg10 = 0、avg60 = 0.02；swap 只作诊断，不替代原可用内存门。
- `admit_new_worker=false`，现有 worker 未中断，automatic trading 为 false，broker queries 为 0。

源码在保存这份判断后立即拒绝，因此没有 acquire lease、same-PID compute exec、Torch、模型 loader、resident constructor、child restore 或六次计划前向。原 resource / HOLD / priority 条件没有放宽，也没有关闭他人服务或为了过门再测一次内存。

H 请求仍是 CPUQuota 200%、MemoryMax 6 GiB、nice 15、210 s 监督上限。源码已通过实际 cgroup 检查才到达该位置，但失败前未将完整 cgroup 字典另行持久化；不将请求字段冒称保存的内核原始快照。Python 与 H 的其他资源条件维持已审合同。

## 真实计数与保存字节

v2 原 stdout 2147 B，SHA256 `cbddb0da1843b39c8c2277cf4e50dbf38cf19db825c313cd3caac7274eb16b99`；stderr 为空。原配置/bootstrap 检查 started=returned=1；其余模型相关 started/returned/observer 计数全部为 0。

终末前的 CPU 快照为 self 0.20354813 s + 已回收子进程 0.002632 s = 0.20618013000000002 s；墙钟快照为 0.2197778020054102 s。它们不是完整解释器退出计时；独立 durable exit 1 同时保留。

v2 源码/输入传输是另一个纯工程事件 `1a29c95cf15-d253-88b8`，42 文件、247,241 B 全部 fsync 后逐字读回，CPU 快照 0.022898961 s、墙钟快照 0.02462045382708311 s。传输没有目标导入或模型前向，不能与神经计算混计。

## 后续路线及当前限制

当前不再提交 v2，不重新探测内存、不降低 8 GiB 门槛。云备选方案已单独准备：同 SHA base/adapter、同三条保存输入，在 HeptaRuntime 正式允许私有输入的 GPU 路线建立新的完整数值基线。它必须记录新硬件/软件 epoch，不能宣称与历史 Pocket4 输出字级相同。

已保存的旧 private CPU profile 限额不适合本模型；public-ML profile 明确不能承载这些私有输入。必须先核实正式的私有 GPU 合同、owner、容量和可回收输出路径，不能通过改名称或去掉旧私有资源限制绕过。旧 fee UNKNOWN 不因新的账户状态或本事件而闭合。

完整字节档案保存于本地和私有 Git。Library 当前容量不足，因此没有重复上传或删除旧文件。没有生产权重修改、训练、broker 行为或生产采纳。
