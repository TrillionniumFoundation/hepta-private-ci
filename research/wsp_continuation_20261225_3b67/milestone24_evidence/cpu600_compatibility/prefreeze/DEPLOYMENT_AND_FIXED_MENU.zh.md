# 最小兼容部署范围与待审离线菜单

当前状态：SOURCE_ONLY；只写本任务隔离文件并做 AST parse/源码身份比较。科学调用、cloud API、manager retirement、ledger 写入、测试执行、候选安装均为零。原37行 journal 与三次 observer 失败原件没有修改。

## 生产候选范围

| 位置 | 修改 |
|---|---|
| control/router 各自 `stage_failure_evidence.py` | 新 retirement-only 600分支，旧 continuation 不变 |
| control/router 共用 `stage_absence_contract.py` | 按 failure ABI 产生/保留 v1 或 v2 外层证据 |
| control `stage_absence_control.py` | 精确CPU600 profile配对、仅退休使用的 source pins |
| router `stage_absence_router.py` | 固定600请求合同与版本化 manager proof；旧60语义保留 |
| control/router 新 `stage_cpu600_failure_v2.py` | 无网络/数据库/执行权限的纯校验模块 |

物理候选共8文件（5个逻辑模块，两个安装 closure），shared目录保留单一原字源。完整 `CANDIDATE.diff` 对照两个当前已安装 closure 的精确副本。原 adapter、runner、phase sink、CPU600 protocol、resource module、registered resolver、dispatcher、auth/account launcher 均不改。

当前安装文件不等于此前搜到的 Git main `ffc085a6...`，不能拿本包覆盖不匹配的 Git 当前源码。正式集成前须 root 确认 repo/path/current pin。当前只给精确已安装源的兼容 patch，不伪造其 Git来源。

## 部署不是复制两个文件

如 root 以后批准，应 create-only 发布新 control closure 与新 router closure：完整 inventories、规范 closure digest、解释器 pin 与入口路由皆显式更新。原 job release `private-owned-encoder-v1` 的20文件和 runner SHA、所有原 job→runner 路由、现有 observation release 范围均保留。当前事件仍由原 runner 识别，不替换其 adapter 或 private protocol，也不创建绕过 dispatcher 的 alias。

control resolver 已包含实际 adapter `88cd...` 的只读 ABI，但必须在新完整注册 closure 中运行；其 `__file__`、control root、common source、profile source、SDK与原release检验不能绕过。部署前必须重新核当前 installed source/registry，任何差异停止，不覆盖其他会话。

安装回退只能恢复经批准前的**路由配置/源码发行选择**，不回退或删改新产生的 retirement evidence。如果已经产生 v2 manager/router历史记录，旧 v1代码可能无法解释它；因此回退计划必须保留 v2只读validator用于历史读取，不能把旧 UNKNOWN记录恢复覆盖新 observation。这也是部署与执行 retire 须分开审核的原因。

## 待执行菜单（7 unittest方法，91项显式检查）

1. 原37行日志与独立可信 H控制终态：两份 current closure 使用同一原字日志，都须产生 v2 source-bound proof；旧两份validator必须仍拒绝600；legacy continuation也拒绝600。检查H终态不解释为科学成功。
2. 原60路径21项对照：control四family、router三family，各自 prefix24、普通闭尾、原失败open尾。对同一合成输入，原/新退休返回必须逐字段一致，原 continuation 的接受/拒绝也一致。既有原60测试文件不改；本包不冒称这些21项替代本包尚未取得的历史完整测试套件。
3. 原source/state/private合同19项拒绝：四类source错误、schema/profile/wall、attempt、cancel、状态、已存在receipt/manifest、总字节/大小、断尾、hash破坏、空日志。
4. 语义阶段14项：在重新构造合法canonical hash-chain后，拒绝缺prepare、重排、science、未知阶段尾、开放ENTER、未知异常、重复OBSERVED、嵌套异常不符、已成功PUT、重复dispatch；保留完整prefix24的正例。
5. router请求与source-summary16项：原600请求/摘要正例；timeout、profile、bound digest、wrong job、already stopped、confirmed run、outputs等拒绝；v1冒充、ABI digest、伪偶数、未知尾、partial不存在等假声明拒绝。
6. profile/continuation7项：完整600 profile正例；None/旧/错limits拒绝；legacy只接受None；600不进入原SOURCE_ABIS。
7. 完整manager response格式9项：一个显式**合成**inventory/worker的v2 envelope正例；错版本、endpoint仍在、少一次观察、无序/过期、worker未知、声称科学成功或新分配权限均拒绝。此组不会被保存成实际provider evidence。

原 ABI 的实际接受仅指纯源绑定 predicate；实际 manager worker/proc、provider absence、DB fence与注册安装运行尚未执行。没有从反例构造回填生产日志。

## 有界资格请求

`RUN_OFFLINE.py` 必须在独立新输出目录运行，先核 root approval、协议与全部 runtime input pins，再设置1CPU affinity、CPU10/15秒、AS128MiB、文件1MiB、alarm25秒，外部timeout30秒。预声明7方法/91检查；保存完整 unittest日志、两份实际source-bound proof、原输入 before/after、真实资源与首败。没有网络、SDK import、provider调用、科学源码exec、模型/PMF/阈值。测试仅把原科学源码当字符串用于原 payload SHA重构。

root尚未批准本包运行。任何测试首败必须留原件；不能删除反例、放宽门或自动再跑。正式 manager / router retirement 接入另有资源与权限副作用，不能从离线资格自动获准。
