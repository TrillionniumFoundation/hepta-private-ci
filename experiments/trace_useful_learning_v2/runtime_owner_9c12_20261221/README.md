# 显式后代授权与真实持久 readout：§9C.1／§9C.2

2026-12-21，America/New_York。本次把17份实际源码变更和完整证据接入研究交付线。**62项实际运行测试全部通过，2项既有helper保持默认跳过；18项是本片新增用例。** 首轮58 PASS、3 FAIL的原始记录完整保留。

## 这次接通的能力

后代学习现在需要针对固定g1优化目标与实际g2父模型的明确新scope授权，并保留旧scope的全部当前义务。原始Decision成员、精确累计矩和真实Memory/Ledger owner一起绑定；重复包装不会产生新样本，来自另一实际store的相等receipt也不能代替原owner。

新的 `RidgeReadoutSlotV1` 持有真正的loaded g2 head，执行实际特征编码与native forward。Begin、Complete、Aborted和epoch写入真实journal/witness文件对。ACK丢失后可读回原输出；pending冷重开会关闭旧票据；撤回后保留此前提交事实，同时关闭新的输出使用。

这层提供真实readout运行状态，后续g3拟合、发布和持久采用可以据此绑定实际父模型。本片尚未生成或安装g3，也没有将selection、metadata或历史ACK当作模型替换权限。

## 源码、测试和独立核验

| 项目 | 精确结果 |
| --- | --- |
| 实际源码变化 | 17路径：12生产Rust、3测试Rust、2依赖描述文件 |
| 新文件 | 9个；现有首跳和既有恢复/Circuit路径保留 |
| 正常门槛 | `just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline --test-threads 2` |
| 修后实际执行 | 62/62 PASS；2个原有默认跳过入口 |
| 原失败执行 | 61项中58 PASS、3 FAIL；原源码、输出和修订原因保留 |
| 测试源码codex树 | `23d4d28a90d8e2a42df03806e33b820880fbe118` |
| 最终源码codex树 | `5ee4032550726466e550087f3015dbf110788a8b` |
| Root全源身份核验 | 13,603路径、215,991,241字节；baseline/tested/final三组Git树独立重建 |
| 测试后收尾 | 13文件rustfmt字节重放一致；另有一处已审Clippy等价方法引用；无功能重跑 |
| 完整原始包 | 252个成员；归档6,533,117字节 |

包内全部成员、原始失败、测试、修订和格式输入输出逐字保留。包的SHA256为 `b7978a6f9cb1f4921581d8d087fcb32557397bdb09b0d34bd8a5d192861f52b6`；manifest SHA256为 `f46efa565312428157f05b1b5e56fede53cca0120fcc49b1ed11f6381bd798fc`。这类全源身份检查证明被审/被测/被发布的版本关系，不等于逐行语义审计全部文件。

## 修订中必须保留的事实

两项取消测试最初依赖已经关闭的SQL statement事件。修订通过无数据字段的普通tracing phase观察真实SQLx worker，暂停与释放仅存在于测试私有subscriber；取消的仍是真正的公开Future。

到期测试最初把 `now == expires_at` 当成过期，实际合同包含这个端点。现已纠正，并显式重验保留的g1/g2 manifest；同时验证端点合法、超过期限拒绝。原错误断言没有被写成已经动态证明的越期漏洞。

同进程真实owner冷重开与独立进程恢复分别记录。此前模块的A/B恢复PASS不自动证明新增slot已经通过跨进程、Linux或Windows验收。journal容量、64-source上限及跨存储非原子撤回边界仍按原合同公开。

## 可直接复核的材料

- [实现说明与逐项覆盖](package/README.md)
- [最终源码变更与完整清单](package/source-final/FREEZE.json)
- [17路径实际补丁](package/source-final/c1-c2-final.patch)
- [原失败与最终测试用例](package/GATE_CASES_V1.json)
- [Root独立审阅](root/RUNTIME_OWNER_9C12_ROOT_REVIEW_V2_20261221_ZH.md)
- [Root全源、格式及真实日志核验](root/ROOT_INSTALLATION_CHECK.json)
- [Root逐成员归档核验](root/ROOT_ARCHIVE_CHECK.json)
- [完整原始归档](HEPTA_RUNTIME_OWNER_9C1_9C2_20261221.tar.gz)
- [交付文件清单](ROOT_DELIVERY_MANIFEST.json)

后续工作沿固定原始anchor的实际slot拟合、V3原字发布/恢复、原生注册owner持久采用继续推进，分别取得源码、正常门槛和真实运行证据。
