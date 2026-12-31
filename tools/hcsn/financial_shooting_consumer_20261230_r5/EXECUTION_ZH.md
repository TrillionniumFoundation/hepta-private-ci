# 固定金融射击与 reset：唯一执行包装合同

科学源冻结：`b2107d9117126121a1ab6eb560dbe74095ed8078`。原消费者 d231d62、core 4881eea 精确字节不改。请求 `hcsn-financial-shooting-reset-20261230-v1`。本文件冻结时0科学；实际执行必须在根节点审完完整包后沿同一请求进行。

## 1. 输入与源运输

`build_payload.py` 默认只生成 inspect 运输脚本，不执行它，也不导入科学模块。执行 action 必须显式指定；运输源在运行前整体固定SHA。

所有 Python 源和证明文档都以 FILES 明文字符串保存，禁止压缩、编码或隐藏科学代码。只有两个既有JSON数据对象可使用zlib+base64：

- `inputs/FIELD.json`，6,858,811 bytes，SHA `46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6`；
- `inputs/FINANCIAL_RESULTS.json`，137,855 bytes，SHA `199ede83c488c61c2aa275ccb005c03a8b916ff29471d466008618c93e27a492`。

构建器只接受这两个data路径；解码后按固定长度+1限定解压、要求完整流且无多余尾，再核对原始长度和SHA。旧文件若不同则拒绝覆盖。当前纯字节测量的两个压缩数据量分别为1,287,851和22,181 bytes；科学源码保持明文。运输总上限4MiB只是本构建器的拒绝门，不代表提供者profile允许同样大小。正式plan必须实际接受完整payload；若因source/资源门拒绝，记录pre-submit0，不改变门或隐藏代码。

没有下载、安装、凭据注入或未知路径输入。默认原件取自已发表金融ZIP；构建器源清单与完整固定输入哈希进入 EXECUTION_MANIFEST。SOURCE_TRANSPORT 收据保存源/数据字节身份、实际压缩库版本、提供者标签和包装前运输时间；此时间与科学耗时分列。

同一action的运输收据已存在时拒绝再次执行，要求恢复原身份。inspect与execute分别命名。实际provider更换必须如实用builder参数生成相应标签，并保留前一payload未提交事实和仅标签差异，不能把ROG运行标为Colab。

## 2. 科学前实际资源门

`run_isolated.py` 仅默认inspect；inspect读源码、清单及两输入哈希，查询可用CPU/当前内存，**不启动科学、不修改资源限制**。独立worker是全新Python进程，在科学模块导入前：

- RLIMIT_AS硬软均为512MiB；
- RLIMIT_CPU软200、硬210秒；
- RLIMIT_FSIZE硬软均64MiB；
- 实际全部线程绑定同一个已观测CPU；
- PR_SET_PDEATHSIG=SIGTERM；
- 实际round-to-nearest，非-O Python；
- 必须尚未导入tools.hcsn科学模块、mpmath、numpy、scipy。本任务无第三方数值依赖，不安装任何包。

父进程B按现有VmSize向64MiB取整再留64MiB、至少256MiB、最多4GiB；父进程硬/软上限也实际施加。父和worker都在同一CPU，真正的合计地址空间上限是 **B+512MiB**。只有实测B=256MiB时才报告768MiB；不得笼统报告1GiB。ROG若使用systemd外层4.5GiB MemoryMax，只是动态合同的最大准入天花板，不代表本次实际分配或使用。

双方 PID/PGID/start_ticks、affinity、真实rlimit和内存写入RESOURCE_HANDSHAKE。父完整验证worker receipt与固定文件身份后只写一次私有pipe字节G；worker再次核验父身份、资源、源和输入，才运行科学资格。清单不符或资源不符时零科学拒绝。

## 3. 时限和所有权

- readiness握手最多30秒；
- 科学共享Budget180秒（包括输入提升及最终控制阶段）；
- 科学worker外监督240秒；
- ROG外层建议360秒，留下运输、握手、写盘、归档余量；
- artifact必须≤32MiB。超过门保留原件并拒绝，不截断以伪装成功。

超时只清理本次独立child进程组：先核对原PID/PGID/start_ticks，再TERM3秒、KILL10秒。不能扫描/杀死其它账号或请求进程。终态必须记录worker是否真正reaped；未知任务只恢复同一durable身份，不复制执行或自动重试。没有云分配时不能声称cloud release；有云分配时collect/release必须有正式回执。

## 4. 真实工作量和数据保留

主链一次solve、两个精确query、一个有效reset；另外15个reset拒绝入口清楚标记synthetic并要求0额外exp/query/solve。22控制、10总门和每项计数均以 QUALIFICATION_PROTOCOL 为准。包装不能将合成拒绝输入标为真实数值观察，也不能把只读算术复核当作新金融验证。

科学UUID由资格本身生成，外层request另存，不能覆盖UUID。SUMMARY只供小量终态判断，完整RESULTS及所有步/残差/控制保持原字节。包装流式核对FINAL_RECEIPT中的每个文件，拒绝缺项、多项、超大文件、源SHA或UUID/sourcecommit不符。worker被回收后，父包装在finally再次核对完整清单中的全部源与两数据文件；后验字节不符必须将accepted置false，保留独立postflight失败记录。accepted还要求worker exit0、status accepted和完整10个总门。

源运输、实际资源握手、stdout/stderr、开始/终态、部分步骤、失败算术、所有原科学文件进入完整ZIP。RAW_ARTIFACT_MANIFEST逐文件记录哈希。ZIP不丢失败记录，不仅上传摘要。根本没有开始或中途失败也必须留原始收据和阶段，不能冒充数值通过。

## 5. 科学之后的独立保存算术检查

`review_saved.py` 可在原件收齐后单独运行，建议128MiB/1CPU/30秒。它只检查保存误差与日志、64个有理公式顶点，不调用金融/ODE/exp/query。它有独立执行身份、结果和耗时，不覆盖原SUMMARY或科学UUID；其成功不代替原科学10门，也不宣称重新验证全部ODE缺陷证明。

本包装源及manifest/payload固定后交根节点审阅，未获全包准入前不科学执行。正常HeptaRuntime Colab/Kaggle优先；两个云在pre-submit阶段明确不可用时，才沿准入选择一次ROG CPU回退。未知是否已提交时只能检查并收集原请求。
