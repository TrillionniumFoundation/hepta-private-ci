# 原生观察接口接入一次真实导入

[预案](PLAN.md) · [所有者实现](owner.rs) · [工作区构造与核对](stage.py) · [真实入口重放](replay.rs) · [结果](result.json)

固定 [Hepta 5bb826a](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5bb826a44b29a15edfb3edafcae25be5f0c24461/codex-rs) 的 codex-rs 目录树，在单独的临时导出中新增一个研究包。主线 AppServer 本身未改动也未安装任何全局监听器。

1. 原 AppServer 在 Rust 1.96 上通过独立的锁定编译检查。以 public-api 编译库时使用 AppServer 正式导出的观察者 trait 和类型，库检查及本包严格 Clippy 通过。上游依赖有警告。
2. 原始导入准备函数可见性限于其父模块。重放二进制以路径模块直接编入这份未修改的 Rust 文件，调用其 prepare_session_import 和实际迁移库。单独核对捕获、展示解析、选定修订和工作区。独立编译该模块使部分未用接口出现 dead_code 警告。这一级没有启动 AppServer 的 RPC 服务，也没有向个人历史落盘。
3. 在自动清理的临时目录生成一条用户输入和四条助手输出。先展示，另验收成功与明确许可，再调用原生 HeadStatisticsV1。两个线程争用同一许可，恰好一个成功。独立执行 48 遍，每遍输出和首轮结果逐字节相同。输入皆为合成，外部工具调用和真实用户数均为零。

## 授权和统计量

每个 SessionCell 只服务一个受信任的本机嵌入者和一次选定修订。默认宿主可以不装观察器。DisplayOnly 不调用捕获也不能学习。另行授予 ObserveAndHoldKinds 时，核对主目录、选中会话、规范来源路径、Embedded 模式、字节数与内容身份。许可有效期至多 900 秒。持锁执行上游提供的单次捕获回调，回调完成再检查时限，禁止在回调内重入。观察投影和学习分别需要许可。只把明确的用户文本、助手文本和纯工具调用助手行当作可解析子集。元信息、支线、工作目录不一致、重复工具 ID、混合内容以及缺失必要字段均拒绝。工具参数只检查对象形状，不执行业务解释。

获准暂存的是助手输出种类的有界序列和导入 ID。来源长度受 1 MiB 限制，投影上限为 2,048 行。受信任宿主须独立核对真实导入成功、ID 唯一、用户接受、当前训练许可，再提交相应 Completion。权重更新不由展示完成自动触发。错配 ID、主动拒绝或无学习许可都会消费暂存。授权判定、提交、查询和撤回在同一把互斥锁上串行。超时在下一次受锁操作时清理，无后台定时任务。

上一种类作为三维独热特征，当前种类为二元独热目标，均按 Q24 编码。真实库加一个常数偏置，因此 Gram 对角项除以 2⁴⁸ 是前一状态出现数 n，工具目标列对应项除以 2⁴⁸ 是转向工具数 m。向两类各加一次，得到 (1+m)/(2+n)。工具、文本、工具、文本四个事件给出起始 2/3、文本后 2/3、工具后 1/4。检验提前读取、重复提交、撤回前后、修订不符、并发请求和格式错误。

统计量只在本机授权对象内使用。撤回销毁可访问状态，无法收回调用方已经读过的值，未保证内存物理覆写。没有跨用户导出、身份鉴定、用户界面、持久化事务、全局防重复登记或工具执行权限。概率是下一类输出的预测，不能证明这次调用完成了用户任务。

## 重放

Python 3.12 和固定 Rust 1.96。需备好原工作区 Linux 构建所需的编译器、Protobuf、CMake、系统头文件、库及 Cargo 依赖。运行目录从 cell_utility 开始。HEPTA_MAIN 指含固定 codex-rs 树的本地 Git 仓库，所有相关对象必须在本机。WORK 指现有私有临时目录，stage 子目录必须尚不存在。Cargo 首次解析会把新增本包写入导出目录的锁，核验上一份锁里的每个包完整不变后再作锁定检查。

~~~bash
set -eu
study="$PWD/host/import_owner"
python3 -B "$study/stage.py" "$HEPTA_MAIN" "$WORK/stage"
cd "$WORK/stage/codex-rs"
cargo check -p study-session-owner --features public-api --lib
python3 -B "$study/stage.py" --check "$WORK/stage"
cargo check --locked -p study-session-owner --features public-api --lib
cargo clippy --locked -p study-session-owner --features public-api --lib --no-deps -- -D warnings
cargo run --locked -p study-session-owner --bin session-owner-replay > "$WORK/output.json"
cmp "$WORK/output.json" "$study/result.json"
python3 -B "$study/stage.py" --check "$WORK/stage"
~~~
