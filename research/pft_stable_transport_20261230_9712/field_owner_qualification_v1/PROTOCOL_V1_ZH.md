# Field-owner 纯接口合同：一次有限资格协议 V1

## 1. 状态和目标

本包是 SOURCE_ONLY_PREPARED，尚未导入待测模块、编译、执行资格或访问任何真实 owner。唯一待测对象是原 field_owner_schema.py（20534 B，SHA256 9e0cf74a6fb1a800cc4612acc250328ac171b9c177cb19d6e04b7f213b38e149）；原公开 blob 5ff4e202d7172c94536083e01c95037ae41777e2 原字节复用，不改变旧版本。

本包针对三个声明验证入口：validate_bundle、validate_inference、validate_transition。它们只返回研究 schema 结果。下文“接受”一律表示结构计划被函数接受；不表示签名、授权、durability、真实 payload、模型输出或跨主机 CAS 已验证。特别是 consistent_publish_CAS_plan_only 不会进行一次真正的 compare-and-swap。它返回 mutation_performed=false，publication_authorized=false。

本次不访问模型、tokenizer、gate payload、真实 Cell 状态、WitnessStore、Outcome ledger、云账户、生产 owner 或任何运行中的未知任务。模型、网络、发布、真实 CAS 和真实 mutation 的计划次数均为 0。固定 public artifact pins 仅作为原 schema 要求的声明；不会把它们解读为本次重新验过的 payload。

## 2. 独立预期与固定记录

FIXTURES_V1.json 是冻结的 253261 B ASCII JSON，SHA256 0173db2788df62c9bc43d69612e11ad637bd9a919eb65e92cbe243184686e8ad。它保存 61 份完整原始 JSON 字符串、64 个固定调用和完整字面预期。所有 owner、lease、permit、witness、Outcome、成本和 receipt 名称均为 TEST_ONLY 合成记录；receipt pin 只是合成字面标识，不是存在或真实签发的证据。

预期的字段、模式、拒绝码和 flags 按已经全文读过的书面合同独立列出。声明中的绑定 SHA 在作者化阶段使用独立的标准 JSON 规范化与 SHA256 元数据 helper 算定，作为文字常量存入 fixture；没有调用待测模块或其私有函数来生成预期。运行时不修改生产常量，不从实际返回值产生 expected，不用 monkeypatch 伪造 owner 授权。

完整成功返回使用规范 JSON 字节相等核对，避免 Python 的 True == 1 造成类型混同；所有 authority、durability、native、dispatch、publication 和 adoption flags 必须仍为 false。拒绝要求精确 SchemaError 类型和精确拒绝码。

| 调用编号 | 固定内容 | 预期类别 |
|---|---|---|
| 1–3 | generation 7、8 和 retained generation 6 的完整声明 | 3 返回 |
| 4–15 | 分别改变 12 个角色之一的 SHA 声明；九个非固定角色必须改变 bundle_id，三个冻结角色必须拒绝 | 9 返回、3 拒绝 |
| 16–21 | 缺 patch、半 patch、bool generation、Q24/F32 合同错配、额外字段、同一 witness owner | 6 拒绝 |
| 22–31 | 重复键、float、NaN、负整数、65537 B、深度、节点数、u64 溢出、转义非 ASCII、bool clock | 10 拒绝 |
| 32–41 | 合法 dispatch 计划，pending/observation 阻止重发，过期、lease owner/fence/generation、intent/请求绑定 | 1 返回、9 拒绝 |
| 42–49 | unavailable、unknown、succeeded、failed 的只读恢复及错误 pending、observation、output、完整成本声明 | 4 返回、4 拒绝 |
| 50–58 | 完整发布计划、陈旧 snapshot、pending、successor fence、permit、witness、Outcome subject/run/ledger | 1 返回、8 拒绝 |
| 59–63 | retained payload 以新代际回滚计划；错误 payload、复用旧 generation、缺 retained、错误 evidence subject | 1 返回、4 拒绝 |
| 64 | 再验证最初 generation 7 的同一声明和同一 bundle_id | 1 返回 |

资格预期合计：64 次公开 API，20 个完整返回，44 个预期拒绝，0 个非预期异常、64 个通过的比较。该数字是预先固定的计划，不是已完成观察。

## 3. 最重要的语义边界

1. 全 12 角色均进入 bundle binding；单独 pin 格式正确不等于真实文件已读。三冻结角色不能更换。其它九角色可在结构上形成另一个 bundle_id，真实材料是否可部署仍未知。
2. lease、scope、generation、writer epoch、frontier 和 durable-intent 都通过字面绑定核对；任何这些字符串正确都不能替代真实签发者认证。
3. pending 恢复只允许 original_request_only，may_redispatch=false；过期 terminal evidence 也不会被转换成新的派发许可。
4. CAS case 验的是 expected snapshot 与新 successor 的版本关系。没有真实存储、竞争线程、跨主机时钟、网络 partition、日志 fsync 或 WitnessStore 实现。
5. 第 64 项、各调用的参数前后 SHA 与各源文件前后 SHA 只证明这次纯函数没有更改所提供的声明。它不证明任意真实并发读者都能获得一致快照。
6. 回滚必须以新 generation 引用 retained payload；证据 subject 必须是 retained generation。失败回滚的检查是计划被拒绝且原输入不变，不是执行写盘失败后的真实恢复试验。
7. 合成 Outcome 只验证 ledger owner、run、scope、subject、generation、terminality 和 pin 结构，不能写成新的 LLM 质量或产品 Outcome。

## 4. 一次运行的资源合同

冻结前不执行。Root 全文审阅和授权后，预期在一台 Linux CPython 3.10+ 的正常运行环境中，以一个进程调用：

    /usr/bin/python3 -I -B /ABSOLUTE_CREATE_ONLY_DIRECTORY/qualify_field_owner.py

不接受命令行参数；同目录包含 SOURCE_FREEZE_V1.json 和 freeze 列出的 7 件原字节。Root 必须另行绑定实际解释器身份与 create-only staging 的权威状态。程序不创建 child，不 spawn，不调用 H、Git 或 cloud API；没有 no-handle child 成本问题。正常外部监督建议 CPU 100%、memory 192 MiB、nice 15、timeout 25 s，单个稳定任务 key pft971240-field-owner-schema-qualification-v1。实际环境/进程尚未选择或启动。

进程内硬合同：

- CPU soft 5 s / hard 8 s；地址空间 128 MiB；一个允许的 CPU affinity；FD 32；core dump 0。
- 18 s 一次 wall alarm。wall 异常在 case 层直接上抛，不作为普通失败后继续执行后续 API；没有任何重试。
- 64 API 上限。只有经过源与 fixture 身份门后，才对原 core 做一次 compile/exec 加载；运行前不能把这一步标为已发生。
- 每个原 API 的 raw document 上限仍是 65536 B；唯一超限负例提供 65537 B，原入口须在 parse 前拒绝。
- fixture 整件上限 262144 B；原 core 32768 B；harness、协议、映射各 24576 B；identities 16384 B；status 和 freeze 各 8192 B。
- 两次完整源/输入 roster 读取连同 probe 字节合计不得超过 1048576 B。read 返回后、文件 close 前立即登记 bytes_read / reads_returned；close、长度和元数据通过后才计 reads_completed。
- lstat、O_NOFOLLOW、fstat inode/device、读取后 lstat 大小/mtime 一致性与完整 SHA 前后双检查。源输入不写入临时文件，不创建或修改应用状态。
- stdout 最终 JSON 上限 131072 B。完整返回或精确拒绝、每项输入 SHA 前后、clock SHA 前后与总账均保留在记录中。超限为失败，并明确 report_complete=false、records_retained=false；不得把截断摘要当完整资格证据。
- SIGKILL、CPU hard kill、解释器崩溃、输出 pipe 失败可能没有完整 JSON。外部权威终态/stdout/stderr 必须原样保留，不自动补跑。

## 5. 有限工作上界与成本口径

这不是性能比较。原核心每次最多解析 4 个 65536 B 声明；每个 JSON 的结构遍历最多 4096 个节点、深度 16、数组/对象各 64 项，字符串 512、key 96 字符。保守总遍历门为 64×4×4096=1048576 个节点。parse 内部开销由 raw 字节、CPU/AS/wall 共同约束，不伪称节点账本包含 json.loads 的每个机器步骤。

最复杂的 retained transition 最多 14 次 _binding SHA，因此 64 调用保守上界 896 次核心声明哈希；每次规范正文最多 65536 B，另有固定 domain 前缀。这个上界不含 harness 自身完整性 SHA、解析、Python 分配和序列化；这些成本包含于本次真实进程成本，不能隐去。

attempted 在调用前登记；returned 只在函数返回后登记；schema_rejected 只在实际捕获 SchemaError 后登记；validated 只在全部完整预期与输入不变比较通过后登记。一个异常不能同时计 returned 与 rejection。每个已开始 case 的记录在调用前挂入 report。源码/输入 post-check 不通过，即使 64 字面控制一致也不能报整项成功。

harness 内 clock/RUSAGE_SELF 只记录 main 入口到 post-check 结束的过程前缀。它不包含此前解释器启动/import、最终 JSON 编码与 stdout 写入完成的成本；ru_user/system 和 peak RSS 也是采样时的过程前缀。whole_process_cost 固定 null，由外部权威终态补充；不把内部 timing 当 whole child。stdout 自身最终写入/flush 不在已冻结 report 的 I/O 账本中。

## 6. 成功、失败与交付

成功必须同时满足：全部 7 件源/输入初末 SHA、freeze 原字节不变；64/20/44 固定账本；每项完整 expected 与输入前后 SHA 一致；所有真实执行/授权字段为 false；report 完整且外部终态 exit 0。

失败保留已完成记录、部分账本、错误类型/受限消息、可取得的 source_post 和成本前缀。任何 mismatch、budget 或权威终态未知都不授权重跑。本包不会产生实际 owner receipt。资格即使全通过，也只能发布“冻结研究 schema 的这些合成接口控制通过”，不能发布“Cell 生产接入、真实 lease、跨主机 CAS 或恢复已经完成”。

当前版本的 Git 对象是未引用 payload；Root 是唯一 commit/ref 发布者。这里没有改变活动 gate、head、NDU、Cell 或任何既有运行对象。
