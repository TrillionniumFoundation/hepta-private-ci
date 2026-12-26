# E6 语义证书的最小纯代数资格准备

当前状态：只准备与 AST 解析，测试尚未执行。原 `certificate_algebra.py` 从已冻结设计逐字复制，未修改。资格不导入 Actor、NumPy、Torch、Hepta 或 Runtime，也不读取 checkpoint、TRAIN、selection、TEST、PMF 或已有数值研究结果。

九类人工 fixture 对应原设计的九类接口边界：最低索引 tie、signed zero 原字、严格类型/extent、球面切点、零响应、严格非负组合、未证状态、锚定坐标和首次分歧界。预期值在 `CASES.json` 中冻结；9个测试方法预计进行60次公开代数 API 调用，其中23次返回、37次按合同拒绝。内部有理数辅助函数不另冒称模型或 native 调用。

所有结构化返回都检查 `decision=null`。无矛盾证据不意味着可行；理想线性证据不声称机器算术已认证；记录相同不声称原执行来源已认证。NaN、inf、布尔伪整数、未知键、缺字段、错误长度、非最低索引行动和非零微小列残差都有针对性覆盖。

计划用已观察的本地 CPython 3.12.16、`-I -S` 执行。只导入标准库；已有 `/usr/bin/timeout` 作为外层进程监督器，不属于新增数值依赖。子进程 RLIMIT_AS=128MiB，CPU soft/hard=8/10秒，主测试区 alarm=15秒；最终写盘不声称受该15秒 alarm覆盖。外层25秒 TERM、再3秒 KILL限定整个本任务进程；未声称完整主机/cgroup配额。全部输出含 manifest 上限1MiB。

运行必须有与协议和freeze绑定的独立 `ROOT_EXECUTION_APPROVAL.json`，并采用 `COMMANDS_PREPARED.json` 的唯一操作键与原命令。`results_q1` 以create-only创建，已存在或未知终态不得重发。使用输入检查时保存的同一份原字编译模块；before/after核所有冻结文件和原批准文件。出现失败保留首个结果、调用前缀和真实外层终态，不改源码/预期后在同目录补跑。

资格即使成功，也只证明这些有限人工记录的纯代数接口行为；不构成原 E6 forward、实际权重可达性、NDU改善、质量接受、inverse或生产采用的证据。
