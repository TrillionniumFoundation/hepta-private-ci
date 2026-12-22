# 00 正常 Colab 执行拒绝：真实分支、所有权来源与只读下一步

## 真实结论

原 H job 1a29fcfe3f5-d253-d431 已正常退出，完整 stdout 7,480 B 与 bytes_hex 逐字对应，stderr 为零。正常 router 返回 REJECTED / COLAB_RUNTIME_NOT_TASK_OWNED，唯一 effect 是 allocate，且 runtime_submit_attempts=0、kernel_submit_attempts=0、owned_runtime=false、owned_kernel=false。本轮尚无 provider 准备、模型 forward 或 VJP。reservation= released_not_dispatched 指本请求的预留被释放，不是已有远端 runtime 被销毁。

原件：H_OUTPUT 997f9aae120f4c9a35e44be04fb0a2015bf70b05；H_STATUS 08c9c8d30b607e5b8e3cf0e26db38dd0a45b3736；H_LAUNCH a04a650008eb9f63ef990f04073cff42ade24887；原 REQUEST c175eacbadaa3ebbb99522c7f2170dfc1f0f4d48。

因此，该回件没有测试一次新的 allocation POST 是否有可用容量。它证明当前正常 manager 选择了已有 endpoint m-s-use4a4-2hp4tz1xm3bm5，而这个 endpoint 不属于当前任务。原始 00 不重试，01 不启动，旧 UNKNOWN 不改。

## 已冻结源的具体解释

| 依据 | 实际逻辑 |
| --- | --- |
| release-map 2887bd2bc773df0dcaf1eb1b34b1ec5c84081ca4；dispatcher 5a2b22066ddf3f587cda2543aa280cb5e0c3df66，make_plan | action=manage 路由至 private-owned-encoder-control-v1，因而本次 create 使用 control 的 manage_colab，而非 job release 的旧副本。 |
| control manager 77ea65c522ed4a9b36179a2dbebc1af022869415，select_resource | 先寻找同 spec 已分配 runtime；只要存在，立即返回 existing_assignment。只有没有匹配项时才使用 runtime_specs eligible=true 的新分配路线。 |
| 同源 Manager.create | existing_assignment 分支只确认 endpoint 的实际 spec，然后返回 runtime_ready。它保留两个 owned=false、两个 attempt=0，不调用 Backend.assign。 |
| normal base f88d84af0606e27a3fbbbcee36c0a72538c9828f，require_colab_ownership | 正确识别这种未提交、未绑定、未运行的非本任务资源，拒绝并关闭本请求的 reservation。不能删掉这道门。 |
| 同 base 的 probe / execute | plan 观察时没有 active runtime；execute 稍后重新看 inventory。前次 ready 不构成后次分配保证，原代码已明确 quota_is_allocation_guarantee=false。 |
| manager parser | 当前 create 只有 key、kind、accelerator、shape、resource-profile，没有 fresh / require-new-runtime 开关。 |

这些是对固定源码及实际零提交记录的分析，不是对已有 endpoint 原 owner 的推断。它可能属于另一任务或其他交互；本交付没有查询、接管或停止它。

## 官方 SDK 具有 allocation POST 路径，但必须核对实际安装源

已从 googlecolab/google-colab-cli 的 d2d977949417 固定 revision 读取 client.py，完整候选源普通 Git e22ae5a4cc923cc3e1f01db19b8b0317d27197b8（11,772 B，SHA256 7081d2c9decbc9a4cafb4ab89202c7e7a644f72bd74a7e846bffce5344839a06）。

Client.assign 先执行 _get_assignment。若返回 Assignment，则直接返回，不做 POST；若返回 GetAssignmentResponse，才调用 _post_assignment，后者使用 PostAssignmentResponse schema。当前 Backend.assign 设置 retries=0，因此在这份 SDK 里每次最多一个 allocation POST。它没有保证“调用 assign 就新建”的语义。

新分支的必要收紧不能只有“跳过 existing 选择”或“把 owned 改为 true”。当前 manager 的 eligible-new 分支对 assign 返回的两种对象没有作来源区分；新独立版本需要可审计的 POST 来源和任务 nonce。这个潜在边界不是本次实际失败原因：本次根本没有调用 assign。

实际 SDK 的 client.py 还须与上述源完整比对；目录名包含 d2d977949417 不等于全字节证明。只读 observer 已准备，使用 release-map 中真实 SDK Python，借 PathFinder 定位 client.py，不导入 colab_cli，不构造 Client，不读取账户凭据，不发 provider API，不写文件。它完整稳定读取 interpreter、map、manager、dispatcher 和实际 client 源，返回 full UTF8、SHA256、Git blob 和 AST 位置；相同对象再读确保后像一致。若实际源码不同，保留全文差异，不把 upstream 候选当实际版本。

## 可由 ROOT 现在唯一执行的只读请求

全部都不是科学重试，不创建 runtime/kernel/notebook，不触旧 UNKNOWN。H 请求直接调用 executable/args，不经 shell。

| 请求 | 完整 REQUEST blob | 有界行为 |
| --- | --- | --- |
| 实际 SDK 源观察 | 7cff1521d2bba68ecd94149175ea1e90f76524af | H 60 s / 512 MiB；observer 内 CPU12/13 s、AS256 MiB、wall35 s；SDK Python -I -B -c。 |
| 当前 qiqian Colab 可用性 | 2257d05ecd30eef17b77f6f5dfd51563c82bd0ff | 已安装正常 hepta-compute evaluate --provider colab --account qiqian --accelerator cpu --timeout 1560；H 管理观察600 s。 |
| 当前 Kaggle 三配置账户可用性 | e38628881d31ebb3f2746a02abab5cdc86a3b84c | 同一正常 evaluate --provider kaggle --accelerator cpu --timeout 1560；只读 quota/readiness，非自动账户轮转或执行；H600 s。 |

observer 源 144504001a3cc917f778b27b9d4d372941aaa87b；完整机械 builder 9f15e574ebc6d24299cdb632bc0bf8c3ef4fd25e；三请求完整 packet d4f9f954147fec4163cab6de45382635c8724fce。builder 的输入只有完整原 execute REQUEST 和完整 observer 源；函数 buildOwnedOwnershipReadOnlyPackets(input,I)。I 沿已资格的 ecfc9c63df9f85c23432d86c4249f37f9a4b88d6。上述请求本 agent 未执行。

正常 evaluate 的 timeout1560 仍是原需求，不改变科学900/600/1560、SDK1980或原 H execute2040。管理观察 H600 与科学预算是分开的。evaluate 可能写原正常 CLI 的本地 bookkeeping；它不调用 allocate/submit，不能称远端环境已准备。

## 后续新 normal 版本的最小设计边界（尚未实现或部署）

1. 用独立、显式、冻结进 intent 的新建模式；旧正常选择和旧请求字节不改。fresh 意味当前任务新 allocation 的所有权，不要求新的物理服务器。
2. 新 task key、随机 notebook UUID、完整 account/spec/profile 与 pre-allocation inventory 先落持久 journal。不能用本次已 REJECTED 的 00 key 再提交。
3. 经已安装并核对的官方 SDK，先得到 scope 与 nonce 一致的 GetAssignmentResponse；若 GET 已返回 Assignment，保留已有资源，拒绝本次新建资格，不把它认作本任务。
4. 在真正唯一 POST 前持久化 submission intent。只在收到正确 PostAssignmentResponse、endpoint 不属于已观察的既有集合且后继 actual spec 完全相同时建立新所有权来源。response 中的 token/proxy URL 不进入报告。
5. 明确 HTTP412 可记录拒绝；超时或不确定 POST 必须保持 UNKNOWN，仅同原 nonce 只读 reconcile，不能补发、换 key 自动重试、通过列表缺失直接认 absent。任何 uncertain response 不能靠布尔常量建 owned=true。已有 endpoint 冲突不允许 unassign。
6. 原 bind / ownership / complete sources / private inputs / 900+600+60 / 全 artifact / collect-release 门保持。新源先做有限 fake-SDK 功能 preflight，覆盖 GET-existing、真正 POST、412、unknown、同 key 不再 POST、foreign endpoint；再经正常注册版本审阅，最后由 ROOT 唯一调度。

这是应实施的条件，不是声称 provider 已提供 fresh capacity；如果官方 API 在该账户不允许新 assignment，应保留真实拒绝。

## Kaggle 合法备用路线的已知能力与缺口

当前 normal base 已支持 private-input-manifest、--internet、私有 dataset 的 input-prepare/input-advance/input-observe、按原 intent 提交私有 notebook，以及完整 hepta-execution-manifest.json 收件。输入总量5,730,683 B小于其64 MiB上限，源上限2 MiB；--timeout 接受1..43200，因此1560本身是受支持整数。互联网必须显式冻结，不能用默认关闭的网络去假称56个公共资源下载会成功。

但当前 private-owned-encoder profile、protocol、attestation identity、remote /content 根和 driver 请求合同明确绑定 Colab；不能把 provider 字段改为 kaggle 后假称同一已审合同。合法备用实现需要独立 Kaggle managed wrapper/身份 schema，调用正常私有 notebook/input 路线，真实记录 notebook/version、私有 dataset 与原输入全字节，设置同一900/600/1560及RLIMIT、使用独立可写任务根并将大准备目录放在输出枚举范围之外，输出仍22科学+4实际 managed 记录，另保留 Kaggle 自身完整执行 manifest。原科学 component、39包/15assets、三个原参数块、768词逐位一致门及两片/8规则均保持。provider-specific identity 可以新版本化，不能捏造 Colab kernel/session 字段。

上次正常 Kaggle 观察为三个账户 HTTP_ERROR；不能据此认定永久不可用，也没有本次 ready 证据。因此先消费上表正常只读 evaluate，再决定是否值得实现该备用接线。未创建 dataset/notebook，未授权自动切换账户。

## 固定科学/收件事实索引

完整26 artifact 清单 207a9650c3e72d309d6555a5b0bcb4af30f114ce：22科学 + hepta-input-attestation/resources + 两 preparation/inventory 记录。旧收件器只接受22+2；准备两件必须由正常外层另全验，不能把26件无筛选直接交给 exact-key receiver。

源推导 selected 参数布局 f97d15e7bb3845194fd2b8e4e7b2b7de3f4eaffc：512 + 512*768 + 512*1536 = 1,180,160 words；原F32 4,720,640 B，每臂F64 9,441,280 B。这是固定 model config/原模型源码给出的预期，尚未有本轮实际 provider 布局。两个四上下文片都按 /8，汇总只逐坐标相加，不再 /2；完整真实参数 VJP 仍只针对冻结 law/feedback/alias、Q32值锚定的 shadow 目标。

原 science packet builder/interface peer dc5378666e50158a17e03ef961099c3f03413e18 已闭；它不替本次实际所有权失败。最终研究成功不能由 H exit0、manager runtime_ready、CLI ok:true 或源门通过推出。
