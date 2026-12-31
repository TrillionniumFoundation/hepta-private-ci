# 后验验证：已完成运行与失败机制的独立核验

固定主线为 `ec32807cbe5e5410f1e1dade0e5117c2612612c4`。先读 `POSTERIOR_FOLLOWTHROUGH_ZH.md` 与 `READ_ONLY_AUDIT.json`。本次没有重复原面板、过滤、模型前向或 LP/BP。原两候选的 high-hazard 保持门失败完整保留。

本目录只发布新增审阅、独立核验脚本与来源索引。`FULL_EVIDENCE_PACKAGE_MANIFEST.json` 描述 ROG 原始 17 文件证据包，不是本目录或 Library 导出文件的清单；本目录由研究包顶层 manifest 覆盖。Library ZIP 保留科学数据原字节，但将含私有运行元数据的原 `evidence/RUNTIME_STATUS.json` 换为字段白名单投影 `RUNTIME_STATUS.public.json`，并另列导出清单。原回执及其原哈希继续私留 ROG。已在主线保存的协议、字段、原结果与事后记录不再重复提交。

完整包也在 ROG `/home/qian-qi/wsp-bd7197-20261231/posterior_followthrough/` 保存。复核应把完整证据及脚本放入新的独立目录，保留已有核验报告，按脚本声明的只读范围运行；不得把这些保存结果的算术核对当作新的科学验证。

新残差方法若继续推进，必须另行冻结协议和执行身份。原报告提出的非负 posterior residual 只是新方法合同；旧零 LP 核验不会因为后继拟合发生而被改写。
