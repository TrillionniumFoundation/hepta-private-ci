# 正式 Colab 上 19 个预注册原件的取回结果

**作业完成，正式收集失败。** 合成字节由公开的 SHAKE-256 输入确定，原始长度 1,522,816 字节。拆成 11 个满的 128 KiB 块、一个 81,024 字节块和四个预声明的空块，另加一个 128 KiB XOR 块、清单和摘要，共 19 个文件，1,656,483 字节。两个独立实现先在本地确定全部预期长度和 SHA，再向 sunfo CPU 提交唯一的正式请求。各文件均不超过 131,072 字节。任务不涉及 HMM 原数据、模型运行或训练。

正式 execute 返回 REMOTE_TERMINAL/succeeded。19 个服务端生成的文件摘要全部等于预承诺，完整合成内容 SHA-256 为 75169c1862aa4eb3dffc65f74c7059eb0805b151ae9b92235c50711f2d0858d0，清单 SHA-256 为 a1928557bd46ce5f97c7fc8241af659658a02f1245b2f40845b3ca4a9dff430c。请求 hepta-hmm-artifact-shards-043f-20261209-colab-v4，适配器作业 11e78622-bd9c-4bd6-9922-a2380bf46227。

规定的一次正式 collect 返回 REMOTE_COMPLETION_UNCONFIRMED，其 observation_error 为 DISPATCH_LEDGER_INVALID，路由状态变为 RECONCILIATION_REQUIRED。该回执没有交付路径或资源释放确认。因而本次的端到端交付门失败；用冻结公式可重新生成相同字节，但这不足以代替从正式服务取回原件。

安装版 release_dispatcher.py 的 _ledger_runner 读取本机 SQLite 路由数据。它用 LIMIT 0 检查 manifest_json 列是否存在，其按作业标识的查询只投影 job_id、idempotency_key、runner_sha256、profile_hash。这个错误码可来自表结构、数据库快速一致性检查、身份字段及一般 SQLite 异常等多个分支。现有正式回执不能确认是其中哪条路径，不能据此归因于文件数、字节数、空文件或某个真实账本损坏。

本地诊断完整保留了两个不同范围的结果。首先，安装版函数拒绝研究临时目录的祖先路径权限，返回 DISPATCH_PATH_UNSAFE，尚未进入 SQL。其路径检查保持生效。随后用两个独立的内存 SQLite 合法样例检查相同的列存在性与作业投影，2 件 16,019 字节和 19 件 1,656,483 字节产生相同的投影结果。这个检查只涉及合成表，没有读取实际账户数据库，也没有修正或绕开生产校验。

V3 在正式运行中确实读回 901B 与 15,118B 两件原件。HMM 科学验证可继续走独立的两件通道，19 件传输问题另记。没有删除正式文件、重提该作业、变更账户或修改服务限制。[两件正式读回研究](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8241)
