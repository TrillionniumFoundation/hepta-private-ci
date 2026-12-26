# 独立 ParentUse 的全进程冷恢复

本层将 Stage6 的新 ParentUse 接入真实 operator CLI。原 Memory row 与 Replay 的30秒初发窗口自然结束后，原训练进程、ParentUse 签发进程均已退出；4次新启动的 CLI 从原 strict journal、真实 Artifact ACK、原 Current/floor 和实际源 registry 恢复相同父模型。其中一次移走 writer-key.bytes 后仍成功。测试和 cold 进程没有保留旧 Published 值，没有重新发布或重新构造过期 SharedExperienceUse。

这是派生父模型的当前读取闭环。还没有在到期后的 ParentUse 中执行新的 ModelUpdate 或发布下一代；Artifact writer/manifest、Memory recovery owner 和 host clock 仍受原有效窗口限制。不是20小时或无限期授权闭合，也不授予 Evaluation、adoption、PoUW 或结算。

## 生产接口

agentd 的 cell_head_artifact_parent_reopen.rs 新增 read_completed_for_parent_use、read_current_publication_for_parent_use 和 load_shadow_for_parent_use。入口必须位于真实 HostCurrentCutMemoryV1::with_parent_use 的不可反序列化借用内。实际 strict journal 的 completed use、candidate 字节与 action binding 必须匹配原已被授权的 origin；实际 ACK、原签名 publication request、manifest、完整祖先、owner trust/storage 和两次 fresh CURRENT pin 必须重新通过。模型字节加载另有首尾 CURRENT 检查，后续 with_derived_parent 仍重复实际用途/Current/withdrawal检查。

历史完成构造和真实 ACK 读取抽出私有共用函数，旧 Replay API 仍须进入旧 live Replay。共享 ACK helper 仅 pub(super)，没有公开不受验构造器。历史 journal 可以保留训练当时的事实；新 ParentUse 只返回派生父模型，不返回旧源正文或授予旧轨迹重放。

operator_parent_use_cli.rs 提供 --issue-derived-parent-use。它在原 live Replay 与真实 ACK 回调内观察私有 origin preview，离开 Memory 锁后，由原 same-user source admin 明确发行新的用途。固定 origin 描述先写入原私有目录，授权发行失败不会由读路径重试。调用者不能提供替代 verifier、签名或模型 producer 身份。

--read-derived-parent 使用 operator_parent_use_restore.rs。它重开实际原 owners 与 strict journal，校验 origin 外层 pin，但这些描述不会变成权限；真正权限必须从原 registry 重新验证。读路径不读 issuer 私钥、不发行或续订 source/model grant、不重发 publication，也不会补建丢失的 floor、origin 或 ACK。每次 callback 的结果和各层 postcheck 均先写入独立原始 receipt；失败不会抹除已执行工作。

## 初发窗口的精确变化

新配置 source_lifetime_seconds 的默认值仍是300秒，只允许15至300秒。它只决定首次创建的新 Memory row 与对应 Replay 的有效期，不修改任何已有 grant。ModelUpdate 的独立30秒窗口、Artifact原300秒writer和240秒manifest、Memory恢复owner和clock的原1小时窗口均未延长。

本次选择30秒，测试还证明301秒配置在provider调用前拒绝。新ParentUse在原窗口仍有效时发行120秒；到期之后的4次恢复使用该独立许可。Stage6已经独立验证过“原窗口结束后发行新ParentUse”的保留对象切片；本层没有把那项发行时序重复计算成自己的观察。

## 实际回归与拒绝

Nextest b417be5a-603f-4dca-bc66-9f7cfd8459b9：1/1通过，0 skipped；测试53.582秒，整个just command72.418532417秒包含编译。仅6次合成原生native observation、1次实际授权fit、2次真实publication；0外部provider调用、0真实用户轨迹。原测试App Server/模拟provider仍运行，但没有持有Cell Published值或这里新建的Memory/Artifact owner；训练、发行、每次恢复均由不同CLI进程执行。

旧Replay实际拒绝为 cognitive scope denied: shared use unavailable。新用途的wrong work、wrong CURRENT以及篡改origin后重新计算外层pin，均被实际源authority以BindingMismatch拒绝；不存在的lease返回LeaseNotFound。移走Memory/Artifact floor及origin拒绝且未补建；移走真实candidate ACK返回original publication has no durable acknowledgement。恢复这些原文件后另一个cold进程成功，没有自动重新签发或重发。

4次成功cold命令从入口到边界receipt、排除最终result写入的实际耗时分别为1.943420708、2.235629750、2.686336500及2.976224625秒。这些是整个读取路径的观测，不是求解器耗时，不与内层计时相加，也不据此声称速度提升。

最后在此前仍可用的同一谱系上，由真实Artifact owner撤回祖先dataset，cold错误精确为Artifact manifest: WithdrawnDataset。该控制独立于source revocation；本层未再做source policy独立撤销，Stage6对应证据仍单独保留。原strict journal/witness和ParentUse发行之后的源registry在cold读取期间逐字节不变。最终fixture已撤回，不得继续视为当前可用。

第一轮编译因跨兄弟模块private helper不可见而失败，0 tests/0 observations/0 fit/0 publication；仅改为模块内pub(super)后第二轮通过。两轮源码、完整stderr/stdout和receipt均封存。

## 身份与可复核范围

受验codex-rs树2c6d68ebe0a4077d235b46bacbb1c9595fd45dac，projection5e84af23047eeee216cd9e15e6833e15df0abc83。格式后code树9b61b6db475b72ace9a5e157ee1731137d5822c6，projection ee62bc3f4534f0e50d6a3da3136802cbf711e91b。精确原受验字节在run/tested-source，原日志run/stderr；不是声称upstream全树执行。

实际operator binary SHA256 4b7ab51b2096ab7ca3327675da63e479fddb26b90264e4436f48d6d306876d8c。Native Codex driver沿用此前已构建SHA2569212a7aed168dcf097314f1782c1f6a71605361290c5c1009dd211d2e88a8b91，本层未重建它。

just fix --locked --offline -p codex-hepta-agentd -p codex-hepta-infer-worker-host 和just fmt分别退出0，用时43.701709000及0.325447708秒。完整warnings保留，选定integration test有41条既有helper未用警告，不是strict Clippy。两个无关旧文件的fix已还原，未因为纯样式重跑。新增文件最长318行；既有native_operator_training.rs原508行，仅补1行默认初发窗口。

## Bazel lock gate已实际完成

继承Stage4依赖变化的原just bazel-lock-update在第05轮退出0，用时128.928837541秒，Invocation52e39398-25df-4af6-965c-61768693dd71。它执行原bazel mod deps --lockfile_mode=update，没有改recipe、MODULE pin、hash或关闭依赖检查。MODULE.bazel.lock执行后没有差异。

此前LLVM下载过慢。保留原60669952B前缀后，用8个标准HTTP206 Range补齐原release171128113B，整包SHA256精确匹配原module的0a120cd02aa4319887b938ed98f34907563e9b4bcdd4a2aed23a1a05dd5a8157。独立最小workspace通过Bazel普通http_file+distdir fetch把同URL/同hash写入原repository cache；未人工造cache条目。之后才执行原just gate。归档保留旧失败/中止日志、Range逐块receipts、整包验证、正常cache fetch和最终just日志。没有导出私钥、临时下载redirect headers或171MB工具链包。

platforms与rules_cc的requested/resolved版本警告仍保留。本项仅关闭Bazel lock-update gate，不是Bazel全构建/全测试通过。输入依赖摘要与Stage6本地immutable head一致，Cargo.lock未改变。早期PR中pending是当时状态，后续以本层真实gate证据补充。

## 下一义务

新批ModelUpdate的actual preview.digest必须继续精确绑定。准备该preview与最终fit之间的权限依赖需要单独处理；不得把配置digest当actual work、放宽现有ParentUse或把origin JSON解码成issuer权限。下一层须明确Prepare与真正训练的不同用途，保留原admin另发、Current/metadata/ACK/祖先撤回和所有已进入结果；它还不在本层资格中。
