# ROOT 审核与应用记录

本次应用以研究分支 `f60f82132080aec361d4d1c40734c493c015d8c0` 为父提交。正常 Git 文件读取确认两旧源仍分别为 `9b45e099134fb06df367fd13eac87f06f26f4980` 与 `db99394dce5e97d1e229b0824374ecc9e083a407`，两个新模块路径均返回 404。

ROOT 全文审阅新增 23 行门、201 行恢复回归、完整差分与独立同行审阅；另核旧生产 owner/构造器、freeze/revalidate/materialize、commit、witness 比较及真实签名 fixture 的相关控制流。没有把相关段审阅再算作整仓全文阅读。

在原单 owner 合同下，新增门要求 ledger/witness 当前 frontier 已确认，再允许当前训练数据使用。真实恢复 constructor 与精确认证幂等重试仍可解除 lag 1；历史诊断读取保持可用。已确认后原 correction/revocation 判定仍执行。跨进程非法并发写入和不可变快照租约不由这项检查提供。

ROOT 独立纯数据接收共 74 项通过：15 件完整内容 SHA256/Git/字节，旧前像身份，5 处生产正逆替换，原测试接线，四源 +234/-0，当前父提交的前像与新路径。读器没有 AST、导入候选、编译、测试或运行模型。

工程状态仍为待执行：全 `codex-hepta-learning-ledger` 的固定源码 test/fix/fmt 门另建。新增测试尚无通过结果；真实 failure-cost learner journal 也未因本修复而闭合。
