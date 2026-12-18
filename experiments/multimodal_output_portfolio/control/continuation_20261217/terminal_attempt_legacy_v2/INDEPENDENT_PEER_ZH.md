# 五个原训练入口的显式 attempt V2：独立静态审阅

状态：PASS_STATIC_WITH_ENGINEERING_GATE_PENDING；本范围未发现剩余静态阻断。此结论不代表编译、测试或真实部署通过。

## 1. 固定身份与阅读范围

绑定完整候选包 `45ecbcad5e7d0e69eed5d44d04cca1262b9ba6e4`；基线为 `aeea160d0d9070dc733fea2496d15cb8d928bbb7`。
容量 V2 是独立前置包 `e8bc35075773406c0652e3a6d971b0e1fa5efd8b`，本候选不能只叠加到不含该版本的基线上编译。
合同 `2a7fb697a99a4eedebfe16a52afaf4495020c31e`、完整精确替换 `2e85e269a418feaeaf935ceca083dee5bc629d4a`、源表 `9b368a8a3817a9ab0c985e1b597f3aa507495eeb` 均已读取。

完整读取新 legacy 模块173行、guard helper60行、runtime515行、protocol380行、attempt adapter161行、observed runtime114行、bootstrap64行。
完整读取实际 fixture support303行、training554行、observed tests118行、process tests110行、table tests162行、native attempt tests130行及合同46行。
另外完整读取 process-memory/lib 两文件的本次差分；process-memory 的实际拒绝方法及相邻类型146–225行也已核对。未把这两份旧正文称作本轮全文重读。
15份最终源全部独立核 bytes/SHA256/Git blob，总166134字节；13个前像使用先前实际 aeea 固定源完整读取结果，两个新路径另作正常404核对。
32块唯一替换均逐项正向恢复最终源、逆向恢复精确前像。新增173/60行不是由差分反演代替全文阅读。
本次只做字符串、文件及哈希核对；未 AST/import、Rust 编译、测试、模型、H、Git tree/commit/ref。

## 2. 实际入口、所有权与终态顺序

新增请求仅接收显式 StableId 加五种原训练请求；handle 对同一内层值执行原队列向量边界检查，非训练和嵌套 envelope 在入队前拒绝。
owner execute 只解包一次。已经附加 store 的五种裸入口明确拒绝；没有 store 的旧组合保持原入口，显式 durable 请求则拒绝缺失 store。
真实调用顺序为原初始 admission → begin 的 journal/witness 完成 → 原训练体 → 原最终 admission → settle → oneshot send。
原 Memory/共享 LedgerWriter/签名/源重验和 fit 算法保留；process→observed 的私有子调用没有二次公共 dispatch，因此不制造第二个 attempt。
新增公开请求、reply、error 和 typed outcome 的递归成员均经过 Box；已读模块层级、pub(crate)/pub(super) 调用范围没有发现可见性阻断。
这不是已编译结论，也未审计全部外部 exhaustive enum consumers。

## 3. 历史、失败与成本

同 ID 在 store 中已有记录时只返回原历史，不执行新 body，不交回历史 candidate；不同有效 body 的重复请求也不被认作等价请求。
调用方仍先受到内层种类和队列形状门约束；不能把任意无效 body 都承诺为可查询。独立 ReadTerminalAttemptV1 保留。
begin 之前的说明/时钟/准入拒绝可保持 not_started；begin 已落盘后的退出或 final 不确定保持相应 pending/unknown，不能把两者混成零成本。
LegacyTrainingSettledV2 的外层 Ok 只表示结算完成；必须继续检查 outcome.into_result()，observed 类型还需检查其原 outcome。
原 Candidate/observed/process/table/outer Err 保持对应类型。final 写入失败只移除成功 candidate；原失败、partial work 和独立存储错误分别保留。
共享 runtime 在最终 admission 后结算，生产者取消等待不自动撤销已经进入的工作；丢 reply 可查历史，但不会恢复可用候选。

旧 Train/TrainBound 没有实际工作计量，序列化明确保留 null；其成功不能推出零 steps/time/memory。
已观测路径从真实 work 读取 sample/cell units、elapsed 纳秒字符串和已有 OS 观察；peak_working_bytes 保持 null。
process whole-process HWM/RSS 的前后窗不转换为 exclusive fit peak；本增量没有重新定义旧 working_bytes 或成本授权。
complete_cost_accounting=false、settlement_io_cost=null、cost_authorization=false 保留。诊断 Debug/digest 不是请求恢复格式、签名或新的权限。

## 4. 容量、平台与真实 fixture

新 Unix 空目录选择显式 CreateEmptyV2；既有 V1/V2 仍只读恢复，显式 host V1 的8次上限不被悄然替换。
V2 的16次仍受既有16MiB及开始/结束两槽预留约束，不能保证所有最大记录都容纳16次。恢复后新增 ID 被拒绝，历史不被清空续训。
非 Unix 自动初始化的旧组合保留；新增 guard 和 settled/config 叶的 Unix 范围与真实存储支持一致。

fixture 包装仅在测试中发送真实 envelope、检查 witnessed final/实际 work/null，再交回原 typed outcome，未用 caller 自报结果替代真实 owner。
已逐调用核普通 Linux native 链13个唯一 ID；settled/config 链用3次原 settled 替代2次 table，为14个。重复查账不消费新 attempt。
原2种普通训练、5种 observed、4种 process、table 和 settled 的原签名、artifact、错误及工作断言保留。
新增 guard 在已加载真实 base 后核五个裸入口、非训练和嵌套拒绝，同时比较 journal/witness/ledger 未改变。
同 ID 不同有效 body 的历史查账，以及重建 owner 后裸训练/新 ID 拒绝、原文件不变，已落在真实 native fixture 中。
本包没有新测试叶；保留原9叶并增强其行为覆盖，容量包另有2叶。尚未执行任何一个用例。

## 5. 发布与剩余边界

可交 ROOT 叠加容量前置后做固定源 whole-crate 工程门；当前 aeea 工程门不覆盖本候选。
长期可续写、满窗口轮换、跨代 ID 查询、全部 learner/caller 迁移和完整训练成本仍未闭合；本结论仅覆盖这个已附 store 的五个公共入口。
没有改变 DENY_ALL/grants_any、原 owner 权限、fit 科学目标或原失败回执；没有把 bounded diagnostic journal 提升成 NDU 全局 credit 清账。
