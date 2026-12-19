# Microbatch backend 失败返回保全：独立静态审阅

结论：本次固定源码范围内未见静态阻断，可交 ROOT 正常提交并在新源执行独立工程门；未编译、测试或执行候选。
审阅包 e73cba7de0a2ec851c7c2839369f131ca8904763；前像 8bb7cbbd3a7f6febd787b23226546614663a245c，tree ababcc866f75f6a965f6c2412b4d185b2755acd3。

## 原件和范围

完整读取主源 8732ee3eb951ed760876c1227c5eb9f0fcaf7925（585 行）、新模块 a029928cc1c50f86adbce6c5928bb2c0364a670b（95 行）、合同 ac6879bf7a6603eb584b496085b0b30077cb366e（62 行）。
测试 11244345f3b9ecab592ec14d3283c3080a945e49 的新增 244 行全读；旧 701 行原字前缀相同，原 fixture 和 ExtremeOutputBackend 相关正文另读，不冒称全部旧测试语义复审。
独立正常 fetch_file 核两前像 ff31386c185bd3d7001d00680dbc79ad796f527b、7c3a733f064ee837d9a7400148c1eb8fb449156a；新模块路径正常 404。
metrics b8a7cb59d4cb0f1e773f55b9e176ceef3f06f847 共 474 行完整阅读；authorizer 1a59a211111a8cc62743ee505384f942116c5fcc 只读 1–52 行实际授权桥，Cargo 758c2aed704a8a71b5f4514a010d0deb5add0790 全读。

## 实际出口与类型

一次 backend 调用后的 Err、输出验证拒绝、completion metric 追加失败三个实际出口均保留完整原 Result、原计划、原 Option host sample 与同步调用时间。
原 BackendRejected／BackendOutputMismatch／Metrics 错误仍由旧 Copy error 接口返回；非法 Ok(Vec) 仅是未验证原返回，不成为 accepted 数值。
metrics 失败另保原 completion metric proposal；这不证明磁盘已提交或未提交，仍须原 WAL 恢复判断。
数量、请求身份、head、维度、Q24 范围验证均在成功摘要和结果之前；成功路径直接移交原 Vec，不为诊断复制大结果，也不新增 backend 调用。
新增观察的 Clone/Debug 与实际计划、返回、metric 类型相容，错误及 host sample 仍 Copy；Vec 移动发生在验证借用结束之后。
新模块的父级可见构造方法与字段允许实际主调用接线；外部只有只读 getter，无 new/setter/serde 授权构造口，authority() 恒 DENY_ALL。

## 授权、未知与恢复

真实 signed 路径仍先 claim/effect fence、同步 dispatch intent，再执行 backend；错误后 poison、attempted/recorded plan 防重派原字不变。
读取仅匹配精确 plan digest；这是诊断选择条件，不替代原签名权限。getter 不写盘、补完成、退款或重派。
worker 只保最近一份失败观察；前置拒绝不伪造调用或擦掉旧槽，调用者取得的 Arc 可独立存活。重开后槽为 None，原 durable intent 仍阻止该 plan 再执行。
Option 缺测原样保留；metric 原零值仍由 measurements_mask 区别，不能据此填已知零费用。同步 Instant 不是物理 kernel 完成或本次 CPU 成本证明。
panic、不返回、进程终止没有新增观察保证；保留坏 Vec 会延长其寿命，本补丁不声称为任意 backend 新增内存上限。
原 Backend trait、run_reference/run_authorized、ExecutionV1 与 Copy error 兼容；没有修改 WAL 格式和恢复逻辑。

## 回归和独立文字核

两条新 signed fixture 覆盖原 backend Err 和 i64::MAX 非法完整返回，使用真实 authority/metrics 文件；无 authority 时零调用，失败后 poison，重开后 intent 拒重派，旧 Arc 可读。
非法数组四个返回、原耗时、Option sample 均精确比较；另一个 deadline 对应的 plan 不能读原槽。
第三条 cfg(unix) 在已同步 intent 后追加一个不完整尾字节，真实长度门拒绝 completion；未确认 metric 与原完整返回保留，getter 不改文件。
重开仅按原规则截断部分尾部，仍拒绝该 plan 重派；Unix 限定与 advisory-lock 故障注入一致，不隐瞒其它平台范围。
精确差分 fe5e43f882e921a7e1f8c1fd919a9618aa10475b 的五替换、新文件和测试 append 双向逐字恢复；统一 patch 7bc771e2fbba4b6ecf70ede74ff5d6b620d467aa 三文件正向重建同原件。
44 项独立纯文字/JSON/身份核：b0c922627f7f0141698504fc6fe722754cc49183；包括各源码 Git/SHA/bytes/LF、固定前像和新增路径、旧测试完整前缀。
源码 +391/−18，含合同 471 改动行，无新依赖。旧 8bb7 CI 不覆盖本增量；须在实际合入后源进行 whole worker-host 工程验收。

## 未闭合范围

本补丁保全进程内观察，不形成 durable failure/cost settlement；不补 raw F32 producer、真实模型、decoder 或 Group 消费。
内建 reference backend 仍是 reference；没有学习、性能、收益或全局 NDU 最优的运行证据。
此次仅正常 Git 读取/create_blob 和纯文本/数据核对；没有 AST、import、编译、测试、H、科学执行或 ref 变更。
