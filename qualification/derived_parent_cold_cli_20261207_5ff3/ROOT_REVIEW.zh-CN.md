# 根审阅：原 Replay 到期后的独立 ParentUse 冷恢复

审阅对象：Stage7 本地冻结提交 0ba38a877d1401e875d8a321385bc7a0380c5e4e；远端分层 PR #8089、#8090、#8091。此记录只追加独立审阅，不重跑纯样式后的源码，不改变任何原测试身份。

## 源码与原始证据

通过 git show 对精确冻结提交导出资格目录到 ROOT_STAGE7_REVIEW_INPUTS，未读取正在开发的 Stage8 工作树。完整阅读三个新增生产文件、独立 CLI 集成测试及 fixture；将九个既有文件的实际 tested-source 字节与 Stage6 冻结提交 20d8df2ca41a93f393af9b0468fc0ed6f4e38f6d 逐一生成并阅读完整差异。原受验代码和最终格式化代码分别标识，不能将文档发布树当成额外执行。

三个关键生产文件 SHA256：

- cell_head_artifact_parent_reopen.rs：a0ffeff892f7bc309ac12288982ec0c39d2b3ab23dd7b5b83535379f30303b6f。
- operator_parent_use_cli.rs：54a7cc6aed154c21702a815e0768afdfcf4e0e156a3899a2591ef887d8f4365e。
- operator_parent_use_restore.rs：ba013abefa4a1cae04f49258651bee7aa947f43193e35279f8cc4f6caca4307d。

读取完整原始 stderr（56342 字节，SHA256 44691eac6ee3cbb6095b547259cc8b0223d27e1cb174679f6fff90fc8061068b），核对实际 Nextest、警告汇总、receipt、case/summary、verification、source-identities 和 Bazel 原门禁输出。受验 codex-rs 为 2c6d68ebe0a4077d235b46bacbb1c9595fd45dac；格式化后为 9b61b6db475b72ace9a5e157ee1731137d5822c6。不存在格式化后重跑资格。

## 授权与历史恢复判断

旧 Replay 入口仍检查真实 live Replay。新增历史 completion 共用构造函数为私有；只有在新的 CellHeadParentUseEntryV1 借用中，才能把实际 strict journal 的 artifact、binding、completed-use 身份同原 origin 相等比较后继续恢复。ACK 共用 helper 只扩大到父模块内部，没有提供公开的未经检查构造函数。

恢复依次重新检查原始 publication request、真实 durable ACK、manifest、完整 Artifact 祖先、当前 owner/storage 与明确 CURRENT pin。加载精确模型字节前后再次读取 CURRENT；后续 with_derived_parent 仍执行 ParentUse、用途、Current 和 Artifact postcheck。origin JSON 和其外层哈希只描述原事实，实际许可仍来自原 registry，不能通过篡改 JSON 后重算哈希获得。

发行入口从仍有效的真实 Replay 与实际 ACK 回调产生私有 preview，离开 Memory 锁后才由原 same-user source admin 显式 put_lease。冷读分支不发行许可、不读取 issuer 私钥、不重发 publication，也不补建丢失的 ACK、origin 或 frontier。各个已进入回调和 postcheck 的结果先单独落盘；事后失败不会抹掉已进入的工作。

初次 source_lifetime_seconds 只允许 15..300，默认 300。它只缩短新建 Memory/Replay 的初发窗口，不改旧许可，不延长 ModelUpdate、Artifact writer/manifest、Memory recovery owner 或 host clock。

在所审阅的有限接口中，未发现通过冷恢复重新制造旧 Replay 或绕过原 Artifact/当前源检查的路径。

## 实际执行与精确边界

Nextest b417be5a-603f-4dca-bc66-9f7cfd8459b9 实际 1/1 通过、0 skipped，测试 53.582 秒，整个 just command 72.418532417 秒。日志保留既有 patch/metadata 警告、集成 fixture 41 条 helper 未用警告；这不是 strict Clippy。首次编译失败只涉及兄弟模块 helper 可见性，0 个测试、0 次 fit；其原记录保留。

实际产生 6 个合成 native observation、1 次授权 fit、2 次 publication。没有真实用户轨迹或外部付费 provider 调用。30 秒的原 Memory/Replay 到期之后，训练和许可发行进程都已退出，4 个独立新 CLI 恢复了同一个 generation-2 父模型。测试及这些冷进程没有保留原 Published 值。

本层新 ParentUse 在原许可到期前发行，120 秒窗口独立存在；不得把 Stage6 的“到期后发行”观察混写成 Stage7 的发行时序。移走 writer-key.bytes 的一次成功说明冷读没有依赖该签发私钥，不等于所有 owner 均可缺失。

错误 work、CURRENT、伪 origin、缺失 lease 在实际源边界拒绝；移走 Memory/Artifact floor、origin 或原 ACK 后拒绝且不补建。恢复原文件后再次冷读成功。最终在先前可用的同一谱系上执行真实祖先 dataset withdrawal，得到明确 WithdrawnDataset。该控制与 Stage6 的 source-policy 撤销测试分开记录。最终测试 fixture 已撤回，不能继续视作可用父模型。

冷读期间 strict journal、witness 和发行后的源 registry 字节保持不变；0 次冷重发布、0 次到期后的新 fit。这关闭的是当前父模型读取的跨进程连续性，不是跨代新训练或长期无限续用。

## Bazel 原门禁

读取原 just bazel-lock-update receipt 与完整 stderr，实际 exit 0、128928837541 ns，Invocation 52e39398-25df-4af6-965c-61768693dd71。stderr 确认执行原 bazel mod deps --lockfile_mode=update，并保留 platforms / rules_cc 的 requested/resolved 版本警告。此处没有采纳日志中关闭依赖检查的建议。

输入身份记录显示 MODULE.bazel、MODULE.bazel.lock、Cargo.lock 及相关 Cargo.toml / BUILD.bazel 同 Stage6 不变。原 LLVM 工具链下载和正常 Bazel cache fetch 的来源、整包原始哈希验证与先前失败记录在本层独立保留。根审此项的直接判定是原 lock-update 命令确已成功；不能扩展成 Bazel 全构建或全测试成功。

## 尚未关闭

新 batch 的 actual preview.digest 必须在独立 Prepare 权限下得到，再由真实原 admin 分别发行精确 ParentUse 与 ModelUpdate。训练/发布期间应同时持有旧 parent 来源 A 和新 batch 来源 B 的当前用途。

现有单来源 origin 不能表达任意跨代的全体 source-authority lineage。Artifact 祖先哈希也不能替代原数据所有者当前 policy 撤销；后续须对每个原 owner/domain 建立并检查 typed aggregate lineage。长期 owner 有效期、完整遗忘/合并、真实异构教师、独立 Evaluation、实际收益、PoUW 和结算仍未由本层证明。
