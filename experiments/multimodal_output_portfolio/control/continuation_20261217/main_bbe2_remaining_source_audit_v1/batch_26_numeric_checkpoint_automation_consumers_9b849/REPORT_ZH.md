# Batch26 全文语义审计报告

本批完成固定 main 9b849 的 50 个未覆盖原路径，共 597,992 字节、16,835 行、103 个完整可见阅读段。发现 1 项新的普通功能缺口 F26-01：Browser 具体子进程 transport 在 fallible 构造与 reader 回收顺序上没有完整覆盖资源所有权。另识别出一条真实的固定数值模型测试消费链，并明确其与生产多模态训练的距离。所有 Rust/模型/浏览器/provider 测试均未运行。

## 1. 覆盖与版本

正式前置 ROOT 接受 fixed 1,243 / live dd25 1,245；本批待接收候选为 1,293 / 1,295。fixed commit 9b849ab60cb26677831b3fcac409317093e9585e，tree 87bc796d1993c52fb13ebd1a45edd7b0cc446af2。live dd25 的四个 prompt 文件变化按既有完整 tree transition 证明单独处理，本批 50 路径均不在变化集内；这里只给显式同 blob 映射，不提前记 ROOT 已接受。

固定仓共 12,636 个 blob，完成候选后仍有 11,343 个未覆盖路径。因此本批完成不等于全仓审计完成。最终分类为 8 件 implementation_candidate、42 件 test_or_test_support_source。原 selection 将 test_final_use_issuer.rs 简单归实现类（9/41），首次元数据核验暴露其与已接受目录计数不一致；按明确测试源码与前置目录的八件测试归类作单路径修正，原 selection 和失败记录保留，50 路径/blob/阅读信用不变。每件完整 pin、字节、SHA、行数、段清单见 SOURCE_IDENTITIES、READ_SEGMENTS 和 SOURCE_REVIEW_MATRIX。

b26r076/b26r077 的显示截断保留零信用，完整替代段为 b26r078、b26r079、b26r082。初始 RAW 目录仅做过一次精确重命名到 sources，源码字节没有变。三个 model/CSV 依赖作为 supplemental 数据阅读，不抬高新 50 源信用。

## 2. F26-01：Browser 具体 child/reader 生命周期

`codex-rs/hepta-agentd/src/browser_servo.rs`，Git ddbe16856acb1aedc3f533cd080dae392d6e47a2。690–692 行已 spawn child，693–716 行仍有 fallible pipe/reader setup，拥有 Drop 的具体 Self 到 717–722 行才成立。原 reader 创建失败返回路径没有显式子进程 cleanup owner。

699–710 行的 reader 使用 capacity-one channel 发送结果。758–764 行 Drop 在 receiver 字段仍存活时 join reader；若 reader 正等待 send 的容量，杀掉子进程不会自动解除这个通道等待。静态源码不能保证这里的 join 完成。没有执行这一条件，没有报告实际泄漏/hang 或外部安全事件。

原 845–1142 行三个测试用 ChannelTransport，验证 protocol/final-use boundary，没有验证具体 ChildBrowserTransport 的构造和回收。最小方向是 child 成功创建即由 guard/owner 持有，所有早退都走同一资源责任；关闭 receiver 必须先于 reader join，同时分别记录终止请求与实际退出。完整设计和正常回归需求见 FUNCTIONAL_FIX_DESIGNS_ZH.md、REGRESSION_PLAN_ZH.md。

本项与 F21-01 属于相同一般资源责任模式，但生产类型、文件和任务机制不同，不把已有 CognitiveTestHost 修复算作本项已修复。与 F25-01 typed SharedImmutable 契约也不重复。本批没有生产 patch。

## 3. 需要给予的实际数值源码信用

`hepta-intelligence/tests/intuition_frozen_qualification.rs` 40–169 行读取冻结 model 的数值参数，并对 Q16 特征计算 utility/confidence/OOD 与固定 CSV 指标；197–341、450–598 行连接 qualified policy。补读的 model Git 1ac1c64287df27347b3f126224e5d30872f19aab 确含六个数值参数。不能把这一路径笼统写成只有空模型标签。

同时它完全位于测试，未优化这些参数，未调用多模态 encoder，没有本次实际测试回执。测试自持的角色签名 fixture 也不是运营角色独立的事实。metrics 断言仅表示待执行回归要求，本次没有计算分数或宣布阈值通过。

hepta-neuron 的 Q24 sparse、Q32 step、population projection、cell_split 和 journals 源码测试也调用实际数值 kernel。checkpoint DTO、recurrent state 分片和 plasticity registry 的真实定义都予保留；它们不能替代 learned head tensor 读取、optimizer 更新或生产训练恢复。详细逐文件结论见阅读矩阵。

## 4. 控制面已具备的接线与不能扩大之处

automation.rs 58–182、185–209 行把 BeforeAdmission 和 OutcomeUnknown 分开，后者成为 DispatchUnknown；245–348 行的 scheduler 对 admitted tick 保留结果记录责任。automation_recovery.rs 464–489 行只用 ReconcileOnly，390–423 行先对齐 TaskFlow 终态再完成 occurrence；缺失历史和超时保持 indeterminate。查页最多 16×100 并共享五秒请求观察 deadline，不把这一局部限制推广为包含 connect/store 的总 wall 上限。

automation_effect_host.rs 228–382 行区分 settled 本地回执与新 live-fence provider contact；384–410 行刷新真实 revocation head；572–605 行的 Accepted/Unknown 不被当成 Completed。automation_service.rs 102–142 行区分普通宿主 shutdown 与实际 quiesce/drain 证明。这些是现有生产控制面的源码事实，没有本次远端操作。

`hepta-native-gateway/src/lib.rs` 1–49、105–168、266–365 行有清晰的 closed/read-only live shell 合同。没有 model invocation 是故意限定，不能当成默认应打开的缺线。其 health/status 与测试 FixtureAdapter 不证明 encoder、训练或新资源可用。

## 5. 回归与实验信用

runtime_codex_crash_matrix.rs 定义的是本地闭合状态模型；final_use_process.rs 则含真实子进程测试调用源码。全部未执行，二者不能互相替代。runtime cell_split_tests 的 Linux fsync 资格测试明确 ignored 且依赖外部 interposer，未被解除。objective_run_tests 的持久 run-start/schema 不等于数值权重 checkpoint；canonical route 的 digest receipt 和人工贡献值不是新的 NDU forward。

本批仅运行 stdlib 元数据字节/行/集合检查。其结果用于证明源、阅读区间、历史接受与候选并集一致；不证明 Rust 能编译、测试通过、功能缺口已修好或研究目标闭合。

## 6. 下一固定范围

NEXT_SCOPE_PLAN 固定下一批 50 个新路径、1,038,143 字节：22 件 TaskFlow/automation 实现继续当前 Agentd caller 的 owner/store/recovery/HCSN 链，另结合 memory/context/objective/prompt 消费回归与生命周期测试。新范围当前是身份准备，未给语义信用；不执行源码、网络/H、测试、模型或 refs。

完整训练消费者说明见 TRAINING_AND_CURRENT_VIEW_CHAIN_ZH.md。当前应保留“有真实数值组件和若干集成路径，但本批没有证明全模态 encoder→learned forward→recursive NDU→参数更新→checkpoint 重载闭环”的范围结论。
