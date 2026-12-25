# 两个已声明原日志前缀：输入与预测可恢复性核查

本方法尚未读取原前缀。唯一待审运行固定访问 pocket4 上两条已保存奖励记录声明的路径，分别只读前198,550和748,091字节，总计946,641字节。不会打开日志后缀、其他日志、数据库、WAL、OMS、模型、特征文件或新的奖励快照。

## 1. 直接来源和不可偷换的边界

既有奖励核查 `reader.stdout` 完整原字117,662B，SHA256 `841d8103a4f49d506f26ff410222d4e265f02559fbf7c1ce4618a89bb76c8ee6`，来自唯一原作业 `1a23b41a00e-e37d-3c52`。它私存了5个已观察闭合episode；只有既定索引3和4具有上述原前缀声明。本次选择由该先前声明机械确定，不按金额、结果、预测准确率筛选，也不查询更新的eligible集合。

`CLAIMS.private.json` 从这些已存原字独立重取2条不可变奖励副本及其input_attribution，逐字核副本哈希、reward/episode ID和完整声明相等，然后固化输入ID、预测ID、request ID、prompt SHA、行为model ID、producer manifest SHA、open command和该episode全部command IDs。没有执行原producer函数。完整奖励来源保留私存；不把自洽的producer声明升级为上游身份认证。

两个episode声明BTC.USD；原 `financial_value_data.PROFILE` 为EUR.USD/25,000/EUR方向语义。读取成功也不改变该不匹配。三条原INPUT_UNBOUND记录不被本次补造；历史460仍是原计数器，不做COUNT或统计样本声明。ACT40问答标签不参与join。

## 2. 文件稳定性与唯一读取

每个固定源路径须为本用户所有、仅一条硬链接、无组/其他权限的普通文件。固定步骤为lstat、O_RDONLY|O_NOFOLLOW|O_NONBLOCK打开、fstat同身份、只读声明长度、fstat、lstat再同身份。签名含device/inode/完整文件size/mtime/ctime/mode/uid/gid/nlink。允许原文件比声明前缀长，但从不读取后缀。

原读取分块直接写入新私有目录的对应PREFIX文件；短读、源变化、哈希不符、解析异常和预算中断均保留实际可用前缀。结束时仅再次lstat已访问路径，报告独立版本是否仍相同，不声称两文件原子快照。每次原路径最多一个open/一次顺序prefix读取，无自动重试。

完整内容SHA须等于先前声明，且前缀最后字节为换行。两文件分别处理并保留成功或失败；第一文件的非预算错误不会触发替代源，第二固定文件仍可观察。任何目标技术性不完整使整轮失败，不挑成功子集作为完整运行。

## 3. REQUEST的确切内容合同

读取所有声明前缀内严格UTF-8 JSONL记录，拒绝重复键、非有限JSON常量、解析后非有限浮点数和越界结构。原canonical定义完整复用为：`json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()`；保留默认ensure_ascii=True，不调用原模块。

对每条目标，只匹配 `record.kind == REQUEST`、`record.data`为对象以及同一个完整request_id。必须恰有一条才报告“单一REQUEST”；独立计算canonical(data)的SHA并核input_id，以及prompt UTF-8 SHA。另单列request instrument与episode instrument、request model_id与行为model声明是否相同。保存canonical对象和其原日志行区间；源前缀保留原序列化字节，不把canonical输出声称为原行排版。

缺失、重复、内容哈希不符、字段不符均是明确未绑定结果，完整观察可以成功结束而这些内容检查为false。原主张的hash相同只能证明在通常SHA256碰撞抗性前提下的内容身份；它不证明实际调用者、checkpoint完整字节、动作因果归属或收款真实性。

## 4. Forecast恢复必须声明搜索域

现有closed episode使用 `IDENTICAL_RETURNED_OBJECT_AT_ORIGINAL_DURABLE_PREPARED`。本地尚未恢复 `hepta_decision_attribution.verified_bindings` 的完整部署源码，因此不猜测所有实际记录都叫FORECAST，也不把legacy导出的形状当作此类记录的语义证明。

固定方法枚举该目标**自己的固定前缀**所有JSON记录中的全部dict节点，按同一个canonical定义与既有forecast_id比较。保留每一个命中行、JSON pointer、原行SHA和对象字节；相同对象重复出现允许保留为多个位置，不把它当多个独立预测。若同目标哈希命中不同canonical字节，立即失败。

搜索不解释字符串内嵌JSON，不跟随任何artifact路径；预先固定深度、节点、dict数量和canonical累计字节界。超过界是完整观察失败，不改界重跑。找不到只说明在这个固定搜索域中未恢复，并不证明底层预测或其他特征不存在。

命中canonical对象后仍不声称producer returned-object语义或签名已验证。它是可供下一步源级解释/独立数值复放的真实内容对象，而非质量证书。

## 5. 对应事件、时间和768结构

完整原前缀均私存，所有记录均保留offset/原行SHA/canonical SHA/kind形状/顶层字段索引。只有以下精确匹配的记录进入详细描述：目标REQUEST、目标forecast对象SHA、或在相应ID字段中出现固定request/input/forecast/open-command/该episode既存command IDs。不会因为model ID相同而把无关请求也当成本episode。

对应记录描述包含实际symbol/instrument/model/action/side/quantity等字段及所有显式时间字段；它们仍是原字段，不把读出时间、入库时间或snapshot at_ms代入成交/平仓/holding time。原开始时间如实际存在可报告，但完整行为时序仍须逐环证明。

对这些记录列出feature/embedding/pooled/hidden/representation命名字段和长度恰768的数组，检查该数组是否全部有限JSON数值并保留内容SHA。**形状768不等于冻结Laya encoder的合格F32表示**；没有保存dtype、layout、预处理、完整producer身份与重放证据时，qualified_768_feature_tensor_count始终为0。只有后续明确合同才能赋予数值语义。不会对prompt生成embedding、运行预测头或制造参考标签。

## 6. 单child owner、耐久性与成本

owner固定stdlib Python3.14.4；记录实际解释器完整字节SHA、版本和文件身份，前后完全相同。没有声称复用了旧NumPy/模型数值profile。解释器二进制哈希I/O和源/协议I/O单列为执行身份开销，原业务数据读取仍严格946,641B。

执行前核reader/owner/claims完整pins、批准协议固定预算与两个前缀身份。仅创建新的私有actual_v1目录；已有目录不改不复用。预检64MiB可用空间加1MiB余量，实际写入并读回固定SHAKE reserve，且要求分配块数至少1MiB，失败仍可释放自有reserve写收据。输出初始化属于被捕获区，mkdir失败不写他人的既有目录。

唯一Popen调用只运行已审reader；reader无进程创建、模型或原producer调用。子进程CPU软/硬8/9秒、AS384MiB、单文件16MiB。owner25秒alarm覆盖setup/run/verification；异常仅清理该Popen返回的本次进程组并wait4，最长3秒。取消alarm后做失败前缀保全、完整ZIP逐成员读回与fsync；outer35秒是最后强制边界，最终10CPU/30wall门覆盖完整归档/完整成本写入。该watchdog范围明确，不冒称25秒alarm覆盖归档。

成本使用完整owner RUSAGE_SELF与max(实际wait4 direct-child CPU, 本轮RUSAGE_CHILDREN减entry基线)，拒绝负/非有限delta。不假设绝对children累计为0，不自称未知后代族完整证明。reader只含固定stdlib数据操作的源级审计是单child范围的依据。Popen异常前后实际启动尝试和成功返回PID分开记录；失败不把未知工作记成0。

完整输出至少保留原prefix文件、reader stdout/stderr、源/claims/冻结协议、RESULT、逐项读回的完整ZIP、COMPLETE_COST、最终stdout与权威outer exit。RESULT是归档前状态快照，单独不能证明整轮通过。最终PASS必须同时具备完整收据、成功ZIP读回、post-persistence预算、最终stdout PASS和原job exit0。

这是原输入/预测数据链诊断。无模型、无NN、无价值DP、无训练、无交易、无权限扩展。即使全部结构与内容检查通过，也只闭合对应内容是否可恢复的问题；独立heldout预测质量和新policy反事实收益仍是两个不同待证目标。
