# 本地文件前缀旁路 v1

**[已实现]** 供已有授权的控制器在明确选择时记录来源和外部词法第一名。独立标准库程序，无服务、无默认入口、无模型、无训练、无网络。它不改写 worker 的请求、回复、状态、账本或现有输出。每份回执恒有 `authority=false`。这条记录不能充当主机签署、用户许可、完成、信用、计费、模型更新、部署或采用凭证。

## 接入责任

1. 来源拥有者事前冻结一个计划，调用端独立持有其摘要。从不可变快照提供经过许可的文件内容，以及不泄露标签的稳定文件编号。两个编号即使文件内容逐字节相等也相互隔离。只处理公开或合成测试输入，不传递用户资料。无文件身份或确定顺序时不要调用。
2. 控制器在自身原有准入之后，可传入 `DurableInferenceControl::native_record(id)` 返回的 `NativeRunRecord.request` 序列化字段。普通 CLI 的输出对象没有这份完整输入。不能从终态文字推测、补造或将任意请求当成成功执行。生产者应单独确认文件片段与原生请求、词法输出的对应关系。本程序记录这些调用端声明，单靠摘要无法独立证明该因果联系。
3. 每次绑定一个预先列出的半开字节区间。选择一个独立私有目录，明确一个尚不存在的日记文件。不要复用已有 worker 的 journal。不同批次、权限作用域、文件内容、规则、模型或代次需使用不同计划和日记，不能沿用旧计数。操作端负责判断哪个计划仍受许可，维护最新收据头和归档保留期限。程序不访问账户或认定旧计划仍有效。

## 接口

Python 3.10 以上标准库。命令每次从 stdin 接收一件 JSON，stdout 仅返回这一件结果。外部固定值 `PIN` 是规范计划字节的 SHA-256 小写十六进制。使用 `file_prefix.encode` 的 UTF-8、键排序、无多余空白，取值只含字段名、ASCII、十六进制标签、数组和整数。实际用途必须从可信约定获得 PIN，不能以未核验的读入结果自证。

```sh
python3 -IB file_prefix.py --observe-only --journal "$DB" --plan-sha256 "$PIN" create < plan.json
python3 -IB file_prefix.py --observe-only --journal "$DB" --plan-sha256 "$PIN" observe < item.json
python3 -IB file_prefix.py --observe-only --journal "$DB" --plan-sha256 "$PIN" read < lookup.json
```

- create 输入计划。rule 固定为 `hepta.lexical-hard-prefix-320.v1`。batch 为调用端预定的隔离批次摘要，principal 和 model 为原请求主体及模型名称 UTF-8 字节的 SHA-256，generation 为正整数 worker 代次，producer 为外部固定词法生产版本摘要。files 以不透明文件编号的 64 位十六进制摘要为键。各值含 content 原始全文件字节的 SHA-256、bytes 长度和 spans 列表。区间按起点升序，非空不重叠，允许文件中有未采样区域。每文件至多 8 MiB，整个计划至多 4,096 项区间。
- observe 输入 file_id、ordinal、previous、source_b64、request、lexical 和 producer。ordinal 从 0 起，仅能追加紧接前缀的下一项。首项 previous 取 `file_prefix.initial(PIN, file_id)`，其后为上一项收据 head。source_b64 为标准 Base64 原件的单行编码，程序每次校验全文件和片段。request 只接收现有的 request_id、principal_id、worker_generation、model、payload_digest。lexical 必须是 0、1、2 之一。producer 必须与计划一致。响应含关联摘要、前缀链、原始累计计数、仅供对照的 shadow 和逐项 head。没有读取标签，平票时仍采用当前原始票，不反馈已平滑值。
- read 输入 file_id、ordinal 和外部保存的 expected 收据头。以 SQLite 只读模式重放该文件整条链并核对指定项，返回历史原件。精确重发同一 observe 也会读回原收据，不追加票。缺号、错误前缀、请求重用到另一位置、版本不符等会非零退出。事务结果未取回时先以相同输入重读，不能因旁路结果未知而重发真实业务请求。

SQLite 写事务用 BEGIN IMMEDIATE、DELETE 和 FULL。计划固定，文件间状态独立，同一日记将请求 ID 唯一绑定至一条记录。日志只保留源、请求、主体与模型的摘要以及计数、区间和序号等元数据，不保存原始文件、请求 ID、主体名或模型名称。摘要仍可能与已有资料关联，日记需按内部资料保管。每次重放单文件历史，持久工作量随前缀增长。未测并发吞吐、异常断电、跨主机复制或外部当前性。此处确认的是判定前缀连续的**接收顺序**，不证明物理到达时间。

## 合成功能验证

```sh
python3 -IB test_file_prefix.py -v
python3 -IBO test_file_prefix.py -v
python3 -IBO test_file_prefix.py --transcript
```

`test_file_prefix.plan` 和 `event` 给出完整输入构造。测试使用两个内容相同的合成来源、合成 NativeRequest 同形字段和预定整数输出。每次 trial 进入 13 个独立 Python 进程，不依赖 PID 全局唯一。含一次创建、六次新记录、一次旧请求幂等重读、三次显式只读以及两次预期拒收。另有新计划、代次与模型要求、区间和 243 条五步整数序列的判定测试。

**[未解决 / 纯概念]** 没有原生生产者签收、真实用户采用、独立模型输出比对或前瞻收益证明。旧词法前缀在去掉整组 M10 后按归档顺序反而失去命中，故不允许将本程序输出用于自动晋级。保留已有控制决策和 NO_UPDATE。
