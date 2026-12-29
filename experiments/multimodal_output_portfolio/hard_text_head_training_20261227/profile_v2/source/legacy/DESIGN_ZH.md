# Actor72 独立组合恢复消费 v1

## 输入与唯一新计算

只消费冻结 G 的同一 N2 / 21 路径真实硬生成和评分返回。原 G 的 commit 为 `8bff6e715a365f39e899da537f7232f4304987a1`，source MF 为 `3f70d9e082908ad0166e1dbcf7d3eca99f77945b3f8591fe6301348f0033328b`，executor MF 为 `33c041094e064cdf2d3a68f0a3985433e9174ba3b3ae1b4039446a47fe5b3cf0`。

原 outer ZIP 为 241625458 B / `bb8d663a00d3d11cf420f79c9cc9a72eb1420fbb292249d47f9669971f6d276f`；原 science ZIP 为 120485987 B / `081ff9cff570da0c97236d369fe1e9d267a98f1d69dbb7e69dd26fbb8ec64e4c`。先核这两份完整原件、原失败的正常进程控制和原失败模式，再核新独立只读验收的源、完整归档、正常进程与全部成功门。

新的独立只读验收仍需完整 1342 调用 / 2514 captures / 322 events / 2836 frames 及所有旧 source、目标、返回和 ZIP 门，不减为五份选择性返回。消费只在这些验收已实际成功且根另行授权后恢复五份旧类型返回：dynamic tree、dynamic emissions、dynamic scores、generation seal、target release。Tree 仅由已经保存的字段恢复，不调用 initializer、forward 或重新 seal 成旧类型。

唯一新科学计算是冻结的 35 个路由 CE / 72 参数梯度调用，原 `actor72_external_ce.py` 与所有数值函数保持原字。只改来源 admission；保存的 owner、全部非 actor 块、输入、kernel、ψ、hard G/M、路径费用及额外根费都不变。无更新、无搜索、无 FD，不宣称已验证梯度或递归 NDU。

## 新证据与旧状态

使用独立 `ROOT_COMPOSED_GENERATION_BINDING.json`，记录原 G failed1 与新只读验收 succeeded0 的各自完整 request/start/status/logs、source/executor/publication、result/identities、原 G 两档与新审计单档及各 receipt。缺任何实际绑定即拒绝，模板的空值不能启动。新的 `ndu.actor72.composed-hard-admission.v1` 保存原失败和只读成功两层字段，不借旧 `ndu.actor72.hard-cache-admission.v2` 伪装正常 G 成功。

G source identity 与新 C source identity 分开。恢复的 initial tape 必须绑定原 G MF；新 C 内复用的数值模块逐字对照原 MF。新增准入、执行器、协议和四处字段读取修正逐文件列差异。原 source、失败输出、原 C key 均不写入。

## 执行与资源

新独立目录 `composed_recovery_consumer_v1`，输出 `first_composed_consumer_q1`，key `ndu-actor72-composed-cache-consumer-first-q1-29c216-20261226`。原 C 的 60 秒 work（含完整准入与返回读回）、68 秒 child wait、150 秒 normal、1 CPU、2 GiB、nice 15、384 MiB raw、3 GiB 磁盘准入均保持。没有自动重试；失败保留实际前缀、请求/返回、两流与完整归档。更大的组合只读工作未实测是否在原预算内完成；不把静态源码审查当运行保证。

## Oracle 后续

Oracle 使用同一组合准入，但它需要五个已有返回中的另一组：dynamic tree / emissions / scores 和 static emissions / scores。seal/target 完整性由组合验收认证。原 C 五 locator 缺 static，不能臆造 static score。将原 F64 p 词解释为精确概率并使用 `1-p` 是独立理想实数 law，不等同机器 logword 路径 CE；全部 exact gross/fees、额外根费只扣一次。原 actor menu 与实际结果不改。

当前仅 source-only；原 G 失败、原 C 未执行、新只读验收尚待其独立实际终态、新 C 与 Oracle 均未执行。
