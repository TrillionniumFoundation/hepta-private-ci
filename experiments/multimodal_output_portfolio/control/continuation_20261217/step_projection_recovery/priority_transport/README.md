# 原18格制品的优先传输与分层字节验收

状态：候选实现已完成实际 AST 和16个输入身份检查；8组工程 fixture 尚未执行。这里没有运行原训练、模型、NumPy科学审计、HIA 或 provider 请求。

这组标准库模块解决两个实际接口问题：Colab成功终态要求所有声明载体存在，而正常router collect会在外层验收后自动release。原科学8角色、17个准备输入、167个科学文件和选模规则保持冻结；新的打包格式、wrapper及reader必须有自己的版本身份。

## 三种验收层

| 层 | 成功含义 | 不表示什么 |
| --- | --- | --- |
| direct_core | 根据真实三锚核对provider CAS SHA，立即保存四个alias的原字节；不等待index或ZIP。typed missing和仅能解析的reported JSON分开列出 | 不证明原科学source执行、inner manifest交叉链或数值结果 |
| transport_tiers | 通过固定路径、offset、chunk/文件SHA、ZIP结构、预算与末尾复哈希，确认相应文件字节已重建 | 存在的字节不自动得到原inner manifest背书 |
| tiers | 仅统计原inner manifest实际列出的对应size/SHA；manifest自身由外层/index/alias链绑定。范围分别为4、95、131、167个科学文件 | 不执行NPZ指标重算或PT反序列化，不证明训练质量 |

`integrity_complete` 是外层和传输结构的完成状态。`full_scientific_evidence_received` 还要求原167科学文件均得到相应原始哈希链支持。原科学若报告失败但所有字节都收到，这两个事实可以分别记录；若失败manifest遗漏某文件，transport层可保留它，原链层不会默认算入。14个源码/来源/日志加上167科学文件，共181个原期望路径。

`independent_metrics_verified`、`finite_diagnostics_verified`、`router_collection_verified`、`runtime_release_verified` 和 `release_ready` 在本读取器中始终为false。真实数值审计和资源收尾需要单独完成。

## 写入器

`PreparedExports(directory, identity, budget)` 在开始科学准备之前建立create-only私有目录和全部30个声明路径。四个core、index、delivery尚不存在时使用明确的transport-missing JSON；24个part使用合法空ZIP。初始化先核各文件、四alias总量和metadata/外层日志预留，不会为缩小的测试预算先写超限字节。任何初始化异常都应阻止启动science。

`pack(task_root, prepared, science, deadline=...)` 只处理既有普通文件。deadline必须有限且未过期；source、exports和staging互不包含。它先复制core原字节，再按固定来源/primary、finite、weights顺序打包。每次alias替换都重读当前四槽实际字节，以“减旧槽、加新raw”的差额检查总cap，缺失槽的占位字节也计入。

每chunk为256KiB，ZIP使用可seek的ZIP_STORED、ASCII member名且禁用Zip64；增加的实际结构费用为payload+76+2×member名字节，24个22字节EOCD预先计费。每part严格小于22MiB，payload上限22MiB−64KiB。index、delivery、两路外层日志及可选Kaggle metadata的cap先预留；24×22MiB不作为总量授权。最终provider所有输出仍受512MiB上限约束。

中途停止只保存实际成功发布的chunk前缀，不把不完整文件提升为完整。读取器按实际chunk payload和真正完整重建的文件施加全局上限；未完成尾文件的“原本全长”仅受单文件限制，不能因此拒绝前面已收到的primary层。

writer返回`required_exit_code`；缺科学文件、原科学失败、打包失败或deadline失败时为1。未来实际wrapper必须明确退出该code，并对自己的stdout/stderr各落实256KiB cap；这项helper返回值不等于已部署云端wrapper。私有空staging目录保留在exports外，避免额外文件进入声明载体。

## 读取器及正常收尾

当前reader只实现已核Colab原始execute/terminal/manifest三锚和CAS格式。调用方必须在带外确定三份原件SHA的真实性，不能使用临时拼造的真实任务receipt。它核对五元provider身份、T4/600秒、新wrapperSHA、完整声明名及真实远端路径；只在新私有目录重构，不改CAS、原日志或旧请求状态。

合法顺序为：同job正常status填CAS → 保存真实三锚 → 本reader原字节重构/分层验收 → 独立数值审阅或准确失败记录 → 正常router collect及其release。不得把自动release的collect当成仅下载函数。失败结果不要求质量必须变好，但必须保留可用原件和失败状态。

调用者必须独占稳定的source/export/cache父目录。resolve、nofollow、stat和末尾复哈希用于发现普通替换和I/O变化；这里没有实现可抵御恶意并发祖先symlink替换的dirfd遍历证明。

## 首次工程 gate

冻结8组T1–T8；详细队列、16输入和资源限额在随附协议。主要验收包括181文件逐字节往返；95/131/167分层；原科学失败与运输完成分离；缺core、缺weight、inner manifest遗漏；四core先于index回收；同三锚下缺CAS载体恢复；alias/chunk/path/JSON/声明集合攻击；metadata读后变化；两个预算边界、inf/nan和目录重用/交叠拒绝。

fixture中的JSON/provider receipts完全是测试数据，使用合成job UUID和明确synthetic标记；NPZ/PT只是不可解析的占位字节。原科学Python只作为固定字节复制，绝不import。缺CAS/恢复只模拟读取器恢复，不声称已经启动、杀死或恢复durable collector。

root拥有第一次运行。runner使用Python3.12.16、-I -B、optimize0、1CPU、256MiB地址空间、CPU5/6秒、整段wall10秒和独立cleanup2秒。一次运行无自动重试；即使leader退出也检查和清理原process group。16个source/reference在原处及快照前后核验，执行用runner快照在子进程前后还须逐字节等于最初runner原件。

成功还要求首次receipt写完后的最终wall观测不超过10秒，且supervisor进程返回0。若写后观测越界，仅将receipt重写为失败并返回非零；失败记录的后续写入不产生成功资格。成功receipt中的elapsed明确是首次写前观测，stdout给出写后观测，不把写前时间冒充全部持久化耗时。

fixture使用输出目录内的私有`TemporaryDirectory(prefix="priority-fixtures-")`保存合成测试树；正常context退出，包括普通异常，都会清除该临时树。持久结果只有已生成的source/runner快照、child limits、stdout/stderr、supervisor receipt及成功到达末尾时的verification.json。失败可能只有这些日志/receipt而没有完整中间测试树；强制终止也可能留下临时残留，这里不声称保留了完整测试树或SIGKILL后的可靠临时清理。

本模块尚未获真实provider准入，也没有回收旧18格结果。通过本工程门后，仍需冻结实际source-bundled wrapper、适配原数值审计入口，并完成真实provider输入/生命周期/存储和唯一durable collector合同。旧完整reader与原science源码保持不动。
