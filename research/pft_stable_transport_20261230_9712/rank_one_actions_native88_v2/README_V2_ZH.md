# Native88 Actions V2 待审交付

**修复的是第一次系统元数据读取，不是模型加载或科学门。** 原 V1 的第一条 `read_open_attempted` 对应 `/etc/os-release`；其 `O_NOFOLLOW` 打开返回 errno 40。原回执没有 link target，因此本包不声称 V1 观察到具体符号链接目标。Python 可执行文件的 `resolve()` 在后面，未到达。

`source/actions_once.py` 新增一个仅接收固定 `/etc/os-release` 与 `/usr/lib/os-release` 布局的适配函数。最终目标仍须是普通文件，并用原 `O_NOFOLLOW` reader 读取；入口、链接文本、最终路径和目标身份在读取前后核对。通用 reader、owned cleanup、全部16件科学源和其锁均未修改。完整变化见两份 `V1_TO_V2_*.diff`；源身份逐项列于 `UNCHANGED_SOURCE_PROOF_V2.json`。

`qualification/test_os_release_v2.py` 是六个未执行的小型真实文件系统控制。它只在自己的 fixture 中读文件/链接，含一次原 reader 的 ELOOP 基线、两个非法链接以及一次读后 inode 替换。它不运行 owner main、供应阶段、模型或旧 suite。资源及唯一请求见 `qualification/CONTROL_REQUEST_V2.json`。完整控制进程退出、真实成本与失败 stdout/stderr 仍需 Root 的外层观察。

新 workflow 准备发布位置为 `.github/workflows/pft-rankone-native88-v2.yml`，本包中的同名文件先作为待审源。它仅监听新 V2 `ADMISSION.json`，使用新 namespace/concurrency group/create-only run 目录，保留 V1 的全部供应、科学、收尾与留存预算。**当前 admission 为 false，fresh parent 是占位符。** Root 完整审阅后才可以绑定当前分支头、正式准入并同步 workflow 的 admission SHA；作者没有创建任何 CI run 或改 ref。

原 V1 两份失败 artifact 已由 Root 连同来源发布在 `b75a2d072be35ff90104c8481eef296ae71e8a91`，本包不重复搬运无关日志。原主 ZIP 2,152 B / `bd74fb3c4233ac613038d5142c92b6c473896251d8530fea086ce23faf8cc5af`；delivery ZIP 2,850 B / `c86d20ef0921489c329bc1fb10489853f8cf79ea09bb44ba439d161dd96313e2`。V1 的零科学、错误与费用不因 V2 准备完成而改变。

详细证据、系统合同、控制预言和费用范围见 `ACTIONS_PROTOCOL_V2_ZH.md`。此次作者静态检查的范围为 owner/owned/workflow/协议及精确字节差异；16件科学源只核身份并沿用已有审阅，不重新宣称完成了一次科学实现审核。
