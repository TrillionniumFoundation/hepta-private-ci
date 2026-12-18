# 五个原训练入口的显式 attempt 迁移 V2
状态：独立源码候选；未 AST/import、编译、测试、H、模型或 Git ref。
## 1. 真实基线与兼容边界
基线 aeea160d0d9070dc733fea2496d15cb8d928bbb7；依赖容量包 e8bc35075773406c0652e3a6d971b0e1fa5efd8b 的显式 V2。
15 Rust 文件 +388/-21，其中新增生产模块173行、生产新增245行；没有改原 fit 算法。
新增 TrainWithAttemptV2 { attempt_id: StableId, request: Box<RequestV1> }，只收原 Train、TrainBound、TrainBoundObserved、TrainBoundProcessObservedV2、TrainTerminalTableV2 五种内层操作。
原64槽队列按同一内层值作既有边界检查；非训练和嵌套 envelope 拒绝。owner execute 解包一次，durable begin 后进入原 dispatch。
已附 store 时五种裸训练全部拒绝；尤其 RecoverReadOnly 后不能经旧入口继续 fit。
caller 显式提供并保存 ID；实现不从请求 body、artifact/publication ID、时间或 RNG 代造旧请求身份。
相同 ID 仅回原历史事实，不执行新 body、不返回 candidate，也不证明不同 body 等价。ReadTerminalAttemptV1 可单独查询。
没有 store 的旧组合仍可用裸入口；非 Unix 原初始化不变，显式 durable 请求因无 store 拒绝。
正常 Unix config 新空文件改选 CreateEmptyV2；既有 V1/V2 只读恢复。显式 host 既有 V1 仍尊重8次，不隐式换文件。
本包闭合的是这个 runtime 已附 store 的五个公开入口，不证明全仓外部 caller 或全部 learner 已迁移；未改造 caller 会明确拒绝。
默认分支搜索只作发现；另实际读内部 process→observed 私有子调用及 cross_owner_terminal_relation_tests，不能用搜索负结果证明 research 全仓无 caller。
## 2. 开始、结束与错误
原 owner/admission、共享 LedgerWriter、Memory scope、签名、当前性、控制和发布边界不变。
开始：明确 ID/种类 → 有界 Debug 原参数说明 → journal sync → witness CAS → 原 fit。
Debug 说明仅诊断，不是可恢复请求或签名；opaque resident base 仍由原训练体校验。
结束：原 outcome → 原最终 admission → final记录 → journal sync → witness CAS → live reply。
LegacyTrainingSettledV2 的外层成功只是结算成功；caller 仍须查 outcome.into_result() 及原 observed attempt 内层 outcome。
原 Candidate、observed/process/table 返回与 outer Err 均按原类型保留；历史 readback 永不恢复可用 candidate。
存储失败返回原 outcome/work、当前 readback 和独立 storage error；只剥夺成功 candidate，不覆盖原失败或 partial work。
崩溃/强杀、有界序列化失败、witness不确定保持 pending/unknown；不自动补 final、重训、退款或成本零。
## 3. 成本口径及未闭合生命周期
旧 Train/TrainBound 没有 fit work 计量；即使成功，observed_fit_entry/fit_work/process_work 仍 null，不从 candidate 推零成本。
后三种 observed 路径按实际返回记录已完成 sample/cell、elapsed、原 OS process memory 字节/摘要/版本预算。
observed 的 fit_work=None 只说明其 fit 未进入；不说明源读取、校验、排队或落盘无花费。not_started 也不是 CPU/IO 零。
原 /proc whole-process HWM/RSS 和重叠观察窗不相加为独占峰值；旧 working_bytes 不补数。
complete_cost_accounting=false、settlement_io_cost=null、cost_authorization=false，未增 CellUpdate/选择/effect 权限。
内部 process→observed 私有子调用归同一个外层 attempt，不造第二 ID 或双重收费。
V2 十六次仍是有限窗口。完整历史的明确可续写、满文件轮换、跨代原 ID 查询尚未实现；只读恢复永久不续写。
已有 Unix 部署缺历史的拒绝不变，不能把这个版本称为长期闭环已完成。
## 4. 真实 caller / fixture 迁移
原 native 完整链 caller 改显式常量 StableId；保留全部原训练参数、错误断言、artifact比较及原9个必要测试叶。
Fixture::train 仅用于测试：Unix调用真实envelope、核 final_witnessed/原work/null，再交回原 typed outcome；非 Unix走原旧入口。
原 Train失败/Bound成功2次 + observed5种 + process4种 + table2种，共13 ID；Stage1/config链用原settled3替代table2，共14。
重复 ID 查询不追加训练；16次数不保证所有大记录均装得下，16MiB及两槽预留仍可能更早拒绝。
新60行 helper 在原真实已加载base链中核五裸入口、非训练及嵌套拒绝，实际journal/witness/ledger不变。
真实 Bound成功后，用同ID和另一有效body查询，必须只回原 train-bound历史。
停owner后同文件只读恢复：裸 Train拒绝；新显式ID也拒绝，历史文件原字不变。
原 cancelled/短budget/不足样本/缺relation/旧process峰值/错误Evaluator等均保留原断言；已完成work与原Err从真实结果核对。
原六store测试本增量不动；独立容量包另加两叶。没有新增常量科学检查；未来ROOT正常whole-crate门覆盖增强后的真实fixtures。
## 5. 源码身份与验收
13前像已从实际aeea全字取回相等，两个新路径正常404；32块替换精确逆回。
本包纯文件/JSON/hash，未Rust解析或执行；源码静态ready不等于工程通过。
当前aeea工程门、历史Stage1/config、旧文件与失败回执不被覆盖，新源码须另行正常source绑定工程门。
