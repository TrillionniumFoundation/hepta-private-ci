# F2：完整原始产物集合的 V2 绑定合同

## 结论

原 FINAL 生产器和完整原始归档已找到并读核。F2 不是缺页推测：V1 FINAL 直接绑定协议和决策摘要，但没有绑定它所代表的完整产物集合，尤其不能仅凭该 FINAL pin 确认随后读取的 SCORES 和阶段日志仍是原件。

现交付新增通用 helper、独立 V2 生产入口以及未来 consumer profile 的最小差分。源码已形成，机械验证有实际结果；**没有执行新的科学面板，也没有安装或资格化新的默认 store profile**。原 V1 源、旧 FINAL、已有 frozen_v1 和 F1 重试 fsync profile 都保持原字节。

## 原生产与归档边界

完整原件在私密仓和 Library 中保管。六个直接生产源的 SHA256 与原冻结 QUALITY_PROTOCOL.sources 逐项一致；原归档共 19 件普通文件，所有相对路径、长度和 SHA256 与原 EXECUTION_MANIFEST 一致。归档内固定父目录前缀与 manifest 的 run-relative 路径是两种表示，必须按原格式明确映射。

原生产器依次执行固定 generate、predict、score，在源身份和原完整性检查成功后写 FINAL。原科学门、数据/标签分离、F32 模型字节检查以及 NoUpdate 规则均保留。近期的 Git blob 发布工具是事后归档工具，不修改 FINAL，不能代替执行时的完整集合绑定。

本片没有改变原 write_new 的持久化语义；排他新建不等于新增 fsync、抗掉电证明或跨 owner 事务。原计时/进程关闭合同也不因本片被升级。

## V2 数据合同

新 FINAL schema 是 `hepta.safe-gate.final-execution-decision.v2`；集合 schema 是 `hepta.safe-gate.original-artifacts.v2`。调用者持有的完整 FINAL SHA256 pin 固定最终文件；FINAL 内固定其余 **18 件**的有序路径、长度、SHA256、成员数、总字节数及带 schema 域的集合摘要。

集合包含：

- PROTOCOL、SAFE_COMPOSITE_ARTIFACT、DATA_RECEIPT、PREDICTION_RECEIPT、SCORES、ADOPTION_RESULT。
- inputs、labels、predictions 三个 gzip 原件。
- generate、predict、score 各自的 json、stdout、stderr，连零字节 stdout/stderr 也必须保留。

新读者拒绝未知字段、重复 JSON key、非规范 JSON、错误 schema、缺失/额外/重复/乱序成员、错误总和、布尔长度和符号链接。单件不超过 32 MiB，集合不超过 128 MiB，FINAL 不超过 64 KiB。文件通过描述符相对路径打开，检查普通文件和前后 inode、mode、size、mtime、ctime；读取后返回已核验的原字节。

生产器在原阶段结束后抓取这 18 件一次；原科学完整性检查消费同一批字节，随后集合摘要也由这批字节产生。原进程返回时的内存阶段回执须与抓取的对应日志 json 字节相等。消费者核 FINAL 与完整集合后，直接使用返回字节执行原科学门，避免先校验某份文件再读另一份内容。它不凭摘要重新构造缺失产物，不自动执行、重试或升级旧结果。

新增读取使用原生产器 perf_counter 截止值的同一钟域。消费端的 10 秒仅为本地完整读取预算，不是新科学执行许可。协作式目录读取也不声称其他 owner 的当前权限或多个文件系统事务的原子性。

## 版本入口和旧身份

生产端新增 `quality_execution_v2.py` 与 `run_quality_v2.py`，不覆盖 V1 同名模块。新的执行协议必须事前明确声明两个 V2 schema，并 pin 新 launcher、V2 生产器及 helper；原 require_sources 仍在阶段之前和之后执行。新 launcher 只改 import 指向，原三条阶段命令不变。

consumer 差分只用于**另行冻结的未来 profile**。新 freezer 在构造任何 bundle 前要求显式 V2 QUALITY_PROTOCOL，并把 helper 纳入 runtime pins；不能直接覆盖已冻结的 F1 runtime，否则会破坏原 bundle/source 身份。此处交付的是候选 overlay，不是已注册、已科学资格化的入口。

旧 V1 FINAL 被 V2 读者立即拒绝。没有给旧运行补写 manifest，也没有将事后计算的集合摘要宣称为旧执行证据。若未来协议改字节，新协议 SHA 也必须进入原数据、预测、评分、决策回执；仅包装旧 FINAL 不够。

## 已执行的验证及原失败

|阶段|实际结果|可支持的结论|
|---|---|---|
|完整性 unittest|12/12，exit 0|覆盖 18 件逐件篡改、8 类 manifest 负例、旧 pin、V1、缺失/额外成员、symlink、稀疏超大文件和截止拒绝|
|原 V2 生产器机械夹具|exit 0，3 个明确无模型子进程|保留 NoUpdate；重复执行拒绝且目录未变；评分替换拒绝；旧协议在阶段前拒绝|
|consumer/freezer 拒绝|通过|consumer 拒绝 NoUpdate；freezer 在 bundle 构造或模型模块导入前拒绝未声明 V2 的协议|
|首个机械总门|**outer 1**|保存件读者漏处理 tar 的固定父目录前缀；完整原失败保留|
|独立 R2 保存件补充|outer 0，RESULT 存在且无 FAILURE|19/19 原件路径、长度和 SHA 相同；归档前后不变；V1 拒升级；没有重复前两阶段|

生产器夹具直接编译固定原 require_sources 函数的 AST，并使用明确的无模型文件子进程；不导入或调用原数值模型。它不能替代真正的科学资格。

R1 总门仍是失败，不能把两次执行写成一次全绿。R2 只修检查器的格式映射，没有修改生产候选、重算评分或解析 gzip 中的科学数组。所有新增科学 episode、模型调用、store 采用、Rust、HIA/native、CI 触发均为 0。

另外，在隔离目录对 producer 三个新增文件和 consumer 两父文件加 helper，分别完成真实 git apply --check 和 git apply，全部 exit 0；应用后候选字节逐项精确相同。完整 before/after、最小阅读差分和原始结果在私密交付包内。

## 与 Cell 框架的关系及剩余事项

本片修的是未来研究 store 的“固定 FINAL 与实际消费完整产物不一致”。它不增加 CellJournal writer，不把研究 FINAL 当 CellDecisionReceipt，不改变现有七族/六 kernel 的角色绑定，也不提供 observation decoder、业务采用、当前权限、物理时钟或费用证明。不能据此声称全局 NDU 或持续 RSI 已闭合。

还需要单独冻结新的科学协议、源闭包和预算，才能执行真正 V2 科学生产；之后才能用真实 V2 原件冻结新的 consumer profile 并验证采用/冷恢复。旧 V1 和 F1 仍保持各自已有有限资格。本轮没有更新仓库 ref 或触发 CI，发布由根代理统一完成。
