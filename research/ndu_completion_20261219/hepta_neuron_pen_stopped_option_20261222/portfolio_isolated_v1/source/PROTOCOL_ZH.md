# 联合 PEN portfolio：隔离真实编译与完整行对照
状态：仅源码，未运行 Python、Cargo、Rust 测试、模型或候选 JS；所有新实际值为空。

## 1. 本阶段输入与父链
直接 runner 父为 point index 2d14f0eb0d8b0f72e1dbd74c8360604c0edac394。
科学候选固定为最终 portfolio index 18af29dbebb16d46d39bacf525424d724a5eddb7，包含首错留存修订；不使用未执行前身。
原三个 point 测试的真实完成是准入条件，不能用其 trace 父成功、源码审阅或预计通过代替。
AUTH.point_parent 的 result、manifest、authority、H、publication 五项均留 null。
Root 完整验收 point 后填真实全文件 pin、批准 AUTH pin、完整原 H 身份/终态/双 EOF 与正常发表 commit。
H 字段要求 exit_code=0、complete/durable/terminal/stdout_eof/stderr_eof=true，cancelled/timed_out=false。
result/manifest/authority pin 为 bytes 与 SHA256；前两原件在新阶段首末完整读取。
point 原 authority 由 Root 已验收的 pin 绑定到原 RESULT.authority，并不谎称本 runner 另外读取了旧 AUTH 原文件。

## 2. 固定源投影
四 bundle 解码后恰 183 件、1,987,197 B：178 父成员逐字保留，两 hooks 修改，新增三个 Rust 文件。
原 point core、point tests、trace tests均作为原 crate 库存保留，但本阶段不运行旧测试。
修改的 hooks 仅 hcsn_pen_phase.rs 与 lib.rs；默认 predict、trace、point API 保持原数值体。
新文件为 hcsn_pen_portfolio.rs、hcsn_pen_portfolio_dp.rs 与 tests/hcsn_pen_portfolio.rs。
原两二进制 fixture 完整复制，模型 10,664 B / 2efca33c…，8 行 fixture 500 B / 284a5cc8…。
新测试固定读取前两行 ID 0、1 的 16 字节坐标，策略不读 label 或旧参考 logits。
三个 crate、根 Cargo.toml、Cargo.lock、ci-test/default features 与 24 archive 的版本和 checksum 全部不改。
prepare 在首次源写入前核全 183 项 map、四 bundle、24 项 lock 集；不下载、重解依赖或补入其它 crate。
SOURCE_BUNDLE_01/02/04 原完整 blob 不变，03 只投影上述五目标。
9 件 native 源（8 payload 加 freeze）另加 Root 的 AUTH；support JS 不进入 native 导入或执行范围。

## 3. 独立根与原 Owner
固定 root 为 /home/qian-qi/.cache/ndu-pen-portfolio-isolated-282018167c22-v1。
SOURCE 为 source_v1，AUTH 为 transport_v1/AUTH.json，OUTPUT 为 run_v1。
run_v1 必须事先不存在；本 runner 独占创建 workspace、vendor、cargo_home、target、tmp。
父 point/trace/Native35 工作区、target、缓存均只读；不复制父 build 产物作为新成功。
byte_inputs.py、worker_checks.py、owned_command.py 与 build_profile.py 全原 pin 复用。
新三 Python 相对 point 父 19 hunks，+175/−65，零模糊正反重构均相同。
没有新增 Owner、子进程监督器或通用 I/O 框架。

## 4. 仅五个实际命令
先真实 cargo test --offline --locked --no-run，包 codex-hepta-neuron、target hcsn_pen_portfolio。
沿原 ci-test、x86_64-unknown-linux-gnu、-j1、默认 feature 和固定 compiler epoch。
Cargo JSON 必须含唯一成功 build-finished 与本 source/manifest/test-target 的一个 executable；完整 hash 后使用同一 artifact。
第二次命令只执行 --list，必须完整等于以下三个名字，3 tests/0 benchmarks：
- joint_integer_dp_matches_all_action_orders
- joint_policy_runs_real_points_and_pays_both_heads
- joint_global_budget_closed_output_and_partial_failure
再各一次 NAME --exact --nocapture --test-threads=1；每次 1 passed、0 failed/ignored/measured、2 filtered。
每条仍通过原 Owner 的 kill/drain/wait/ECHILD/group-absence/双 EOF/receipt 字节闭合。
成功最多 1 compile +1 list +3 exact；任何意外拒绝/非零/超限立即停止后续命令，不重放。
原五命令名称为 compile_real_pen_portfolio、pen_portfolio_list、pen_portfolio_case1/2/3。

## 5. 三份完整 stdout 记录
Rust 每个测试输出一个固定 schema 的 JSON 对象；允许其与 test NAME ... 位于同一行。
解析仅移除已核的那个 JSON，保留合法 harness 前缀并核真实 ok/summary；原 stdout 文件保持原字节。
每次 stdout 上限 1 MiB、256 行、唯一 JSON 行上限 65,536 B。
第 1 对象完整保留 40 行，字段为 case/points/paid/numerator/denominator/action/complete_action_words。
恰覆盖 case1 的 16 个状态及 case2/3 各 12 状态，全部完整词数 88；不只比较三个根值。
第 2 对象保存两个真实 point 输出的 20 个 F32 word、spike、used/remaining，及四个另行付费参考的全部 word/spike。
第 3 对象保存共享预算拒绝、40 记录/41 调用边界与原非有限 projection 首错前缀；不把失败已花操作恢复成 0。
完整记录同时保存在 RESULT.tests.records 与 PORTFOLIO_RECORDS.json；每条 JSON 原文 hash 不含末换行，整 stdout 有原完整 pin。
Rust 断言失败时未到达打印处的计量保持未知；原 Owner stdout/stderr/receipt 与已解析记录前缀全部保留。
record.accepted 只表示本固定输出形状/字字段检查，不能代替整阶段或独立 JS 通过。

## 6. Root 独立 JS oracle
native H 不运行 JS，也不在结果中填写 JS 成功。
Root 全文核收 native 三记录、原始流与终态后，只加载三份固定 support 源：
ndu_exact_arithmetic.js（原 8a735bd8…）、pen_portfolio_exact_oracle.js（557ec98c…）、compare_pen_portfolio_rows.js（569e7673…）。
调用原入口 runPenPortfolioExactOracleV1(makeNduRationalV1)，保留完整 oracle 输出与原有限工作账。
再对 native 第一条 record 调用 comparePenPortfolioRowsV1(native_record, oracle_result)。
比较按完整 state key 对齐 40 行，逐一比较 7 个字段组、320 个标量字面值，包括未约分 numerator/denominator 字符串。
比较器额外两次最多各 40 行的形状/唯一性检查，以及每次 48 个候选 key 的固定枚举，不是免费操作。
本文件的 comparison work 只计最后 40×7 字段组，不冒充验证器全部机器指令或硬墙钟上限。
原 JS 自身仍有 state_roots40/visits4096/terminal_words88/回推352 等有限帽，具体见 CROSS_LANGUAGE_PLAN。
独立 oracle 和逐行 comparison 均必须 passed；Rust 单独成功不是跨语言已闭合。
若任何项不等，保留失败和原数值；不调误差、不替换 rows、不 rerun 原 native 阶段。

## 7. 预算与失败收尾
沿父 H600/work540/final580 秒、MemoryMax8GiB、CPU200、私有新增磁盘2GiB。
编译420、名单10、各测试30秒；所有命令仍受同一个 work deadline。
读8GiB/200000 calls、Python写1GiB、metadata8MiB、artifact512MiB、evidence64件/64MiB。
编译双流各16MiB；其余各1MiB。五条 Owner 元数据预留5,570,560 B，余2,818,048 B供本阶段受控 JSON。
三新 JSON 行 payload 最多196,608 B；RESULT 与独立记录文件的两份 payload 最多393,216 B，包裹字段也计原实际 metadata 帽。
正常 bootstrap15 reads、9源2,212,376 B；含重复 PLAN 与四原 Python，固定读取2,319,355 B。
AUTH最大1MiB并预约15个哨兵字节后3,367,946 B，仍小于4MiB bootstrap帽。
43输入角色首末完整 SHA/metadata；两份 actual point 文件各最多6MiB，双读最多25,165,824 B，亦计原8GiB总账。
workspace/vendor/config/artifact/compiler 的原 closing gates不变，source/parent完整原件首末不变。
首次意外错误保存，后续 closing 错误追加；late RESULT/manifest/disk失败须保留 FINALIZATION_FAILED 和原非零终态。
即使较早 RESULT 写出 passed:true，后续 H非零、晚期失败或不完整 manifest都不能验收。
不 rollback、不覆盖、不删残留、不自动 retry。
MemoryMax是请求上限，不是已测RSS；磁盘扫描不是对外部进程的排他空间预留。

## 8. 科学结论边界
新 Rust 固定5次DP、72个内部DP状态/104backups；独立完整词 oracle对40状态/88词。
新真实操作含10次child begin、4个完整point加1个失败prefix、8个已付费head；旧 predict/full_trace为0。
完整理论/控制/费用计划保持 portfolio 最终 PLAN 原字，实际计量待本次执行，不在本包预填。
物理 price、加载/控制/IO开销、真实任务 utility 仍为 null。
三个 synthetic count-table profile只验证有限实现、预算与付费 stopping；不等同训练校准、不证明标签泛化或全模态NDU最优。
两输出是暂停式计算过程，共享全局 operation-vector；不是两个未选中也持续演化的物理 ODE。
所有当期 actual 槽为空。作者只完成不可变源码/字节投影/静态差分，不执行任何候选。
