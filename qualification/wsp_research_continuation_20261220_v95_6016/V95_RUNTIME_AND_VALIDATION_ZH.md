### HIA 实际进展：原生 B49 算术通过，事务接合定位了接口缺陷

B49 专用精确整数内核已经经过正常 HIA 编译和原生执行。13 个固定案例各运行两次，26 VM 与26 native的完整640字节输出摘要均与固定预期一致；覆盖49字scatter、正负零、次正规数、非有限值、保护字143/192/194、错误magic、短输入、最大相反数及预算边界。原生工作区8,192字节，范数累加使用66个64位limb。实际wall为5.488310秒；父CPU为2.562340秒，子进程user/system为2.249992/0.074399秒。这是算术与接口资格，没有运行模型或改变生产参数。[原始实际结果复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/HIA_B49_NATIVE_ACTUAL_ROOT_REVIEW.json)

Q147 的V13接合将原生整数预检放到首个参数页写入前，并把预检、参数写入、质量评价及逆操作纳入同一owner的有限预算。12/12 host回归已实际通过，但其中的fixture不能计成native运行。后继首次实际live在正常代码admission阶段退出2：合成的全零样本误用了要求原始E6中心的 `pack_original_center_image`。该次完成2 VM＋2 native admission后即拒绝，预检／参数intents为空，Actor/PMF为0，wall为2.261480秒。完整124,728字节trace及原失败保留，修订只把这条合成构造调用改为既有 `pack_fixture_image`，生产中心校验保留。该修订单接口资格已单独执行一次并通过；不能据此记成新live成功。

后继V13r2已按该修订实际运行，第二次在 `Session.freeze` 退出2：141,225字节workload以 `utf8` 内联提交，超过正式schema的65,536字符上限。完整285,728字节错误结果私下保留，公开投影剔除嵌入源码。该次同样只完成2 VM＋2 native代码admission，权重预检与参数intents为空，fresh Actor/PMF为0；wall为2.693135秒，父CPU为1.330730秒，子进程user/system为0.392489/0.064790秒。既有正式 `path` 来源支持固定文件与摘要；下一修订须按现有允许根目录和原限额核完整调用链，不能把单接口资格写成生命周期通过。[第二次实际失败](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/HIA_V13_R2_LIVE_FAILURE_PUBLIC.json)

这里的原生边界必须明确：精确整数核和参数页使用HIA/native，来源与中心绑定、持久成本owner、完整Actor和PMF仍由Python执行。当前结果没有证明整套规划、NDU优化与故障恢复已经全部HIA化。

### 独立新世界：统计协议已冻结，修复真实运行映像检查后进入生成

新64世界采用固定的E6、解析RN32、Adam三臂；两域各32个独立世界，排除已知5,520个曝光签名，保留两law的完整路径分布。根节点已核31件冻结来源、20件原物理接口来源和5件实际输入，完整读取新的PMF、性能差分、首次动作分歧及统计代码。状态数和PMF原子不充当独立样本。总错误率0.05分给12个W1事件、8个配对均值事件和8个调用事件；在n=32时，CVaR95的分布无关总体界预先已知没有信息，因此有限样本通过也不能写成总体风险闭合。[完整来源复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/NEURON_V100_FULL_SOURCE_ROOT_REVIEW.json)

此前云端入口拒绝源自实际文件映像身份检查。V99完整记录590条文件映射，发现路径stat与maps设备号不同。后继V101通过正常内核文件描述符检查取得16个完整逐字一致且元数据稳定的配对；15个map_files成功对象的inode吻合，但真实FD设备仍与maps不同。另一个零补齐地址请求返回ENOENT，原失败未重试或删去。该独立诊断正常收集并释放，18件原件1,512,533字节全部核对，最终CPU/wall为1.150077/1.607750秒。它尚未覆盖全部运行库，不能直接豁免旧门；下一版显式合同须覆盖所有实际文件映射，并保留真实FD、完整内容、前后范围集合及元数据检查。[实际映像诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/neuron_v101/RESULT_REPORT_ZH.md)

### Pocket4 本次直接读取：检查点未变，训练与输入问题分别存在

本次完整读取control、evaluation、input三个状态文件并取得adapter完整SHA。训练为114完成、2失败、0运行；adapter仍为9,988字节、`94a8a227…80ee0`。可用内存13,218,459,648字节高于8GiB门槛，但状态同时报告主机full-memory PSI压力和训练／前瞻窗口无法容纳。采集进程虽运行，当前片段215次均为连接失败、0报价，数据仍不可用。三个文件分开读取，不称跨文件原子快照，也不将设备生产时钟用作用户日期或研究时长。[本次完整安全投影与分析](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/pocket4_readonly_v95/READONLY_FINDINGS_ZH.md)

这一实际状态支持继续以冻结检查点在独立资源研究。它不能支持“Pocket4正持续训练且收益未增”的描述；历史完成job之间会重置optimizer，当前没有运行中的训练worker。权重修复、合格行情恢复、前瞻窗口和真实收益验证分别记账，避免把输入或调度问题归因于神经元数学。

### GPT编辑新32实体：原云执行成功，恢复既有输出

原Colab H2任务经正式retained status确认已成功退出、进程组停止、提交次数仍为1，清单包含30科学工件、2日志，科学工件4,498,414字节。随后首次正式collect退出2，返回 `COLAB_ADAPTER_OPERATION_FAILED`，尚未确认完整收集或释放。质量与实际forward计数未读，不能从云端exit0判定E3优于Adam，也不能把收集故障视为科学失败。[新终态、原清单与收集失败](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/research/wsp-checkpoint-audit-20261217-77ebb/qualification/wsp_research_continuation_20261220_v95_6016/new32_H2/CLOUD_TERMINAL_COLLECTION_UPDATE_ZH.md)

已固定的三臂、32实体和六种格式保持；正在恢复原任务输出，不重新执行模型。云端171.674秒是进程收据区间，execute、inspect与collect的管理时间另列，不冒充GPU活跃时间。后处理独审源码在原任务启动后、任何H2质量读取前冻结；恢复原件后才实际执行，原超时、未知阶段及失败费用保持。
