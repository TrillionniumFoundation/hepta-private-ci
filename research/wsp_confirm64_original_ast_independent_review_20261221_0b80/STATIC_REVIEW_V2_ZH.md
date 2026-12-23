# 确认64原AST资格：资源修订v2独立只读结论

最终协议SHA：`e98e9725633dcc48dfc446f576c39adc52fdd7b82363fa11a210cf99ca6155f9`。本审查没有执行Actor、DP、PMF，没有打开世界/Checkpoint内容，也没有发出云请求。

**结论：支持按该冻结v2派发唯一资格事件。** v1的科学合同保留，三项资源边界已在源层修正；最后仍需以正式H回执、阶段seal、最终资源收据、post-fsync stdout及durable exit共同验收。

## CPU继承与串行顺序

controller先将自己设为soft30/hard250并明确采用未阻塞的默认SIGXCPU处置。它预创建两个子进程，在preexec分别设置240/250后，子进程进入stdin门，尚未装载科学阶段。两个fork完成后，父进程降为30/32；这避免了先降hard32再试图让普通子进程提升hard250的继承错误。

两个门分别绑定phase和协议SHA。父进程发送完整token并关闭stdin，`read(256)`才返回。Actor完成、exit0并通过完整seal后，comparison门才放行。等待比较进程只运行标准库入口，不提前装载旧payload、NumPy或DP。预创建等待时间计入整个事件wall，并单列phase等待；没有把它误称科学计算。

额定hard CPU合计32+250+250=532秒，在600秒事件门内留下68秒用于内核记账粒度和边界余量。分阶段soft240失败收尾、hard250强制截止，最终累计children CPU只计一次。这个额定分配解决了v1只有退出后才发现合并超额的问题；不能把信号粒度解释为精确到实数秒的停止承诺。

## 输出预算与终末收据

两个科学Writer各96MiB，controller元数据16MiB且预先计入64字节一次锁，四个stdout/stderr各8MiB，额定合计240MiB，在256MiB总门内留16MiB。`bounded_io.Writer.save`在创建文件前检查单文件与分区额度，再扣除完整拟写字节；失败/部分写入不退还。继承的json/finish动态调用这个受限save，所以没有由元数据路径绕过额度。

日志文件由写入子进程的RLIMIT_FSIZE覆盖；controller读取并保存其独立pins，不重复计入metadata Writer额度。普通metadata manifest、PROCESS_LOGS以及最终receipt各有清楚的身份范围。

TERMINAL_RESOURCE_CHECK通过固定点长度把自身字节计入output_bytes，写盘后再扫描严格相等。随后stdout记录post-fsync CPU/wall/完整输出字节和receipt SHA；需要durable exit0才能作为完成证据。H自身durable日志和运行时元数据明确另列，不能当研究目录之外的隐形零成本。

## 科学字节未改变

独立解析并比较 `rebuild_actor.py` 和 `compare_baselines.py` 的整个world case-loop，两个AST均与v1相等。原joint_deploy、joint_task、legacy_task、allowed_actor、numeric_profile、io_contract、event_io、exact_graph、value_core九份源逐字相同。六份修订源的完整bytes/SHA与最终v2协议匹配。数值profile、模型/world、旧action绑定和失败后的禁止重跑规则保持原合同。

完整静态身份与分区算术保存在 `STATIC_REVIEW_V2_EVIDENCE.json`。v1审查及问题记录也保留，未被v2改写。
