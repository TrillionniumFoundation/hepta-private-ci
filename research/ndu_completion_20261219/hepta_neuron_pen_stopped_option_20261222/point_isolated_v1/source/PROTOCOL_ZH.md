# PEN point-state 独立资格后继

## 当前状态与真实父结果

本包只准备新点状态资格，尚未编译或执行。原 trace 已由 Root 在正常提交 0f44a28f6d6950f3432618eebb99ee1b3cf1f86e 接受：H 1a2b0a9f127-d253-2c47b，三个原 trace 测试、一次 Cargo、一次 list、三次 exact，五个原 Owner 全闭合。原完整 RESULT 为 78,290 B / 90b9cd2c4ae29b346c03c270febb44a6abe2ce019094569a2aaca0bac97996d9；OUTPUT_MANIFEST 为 3,797 B / aa16081d5e7cbf8315de4cb84d0bc6d2a05e72a43b2a4a07235b54a9beaab391。

TRACE_PARENT_BINDING.json 记录本 agent 实际全文读取的六个正常发布文件及保存 JSON 的结构关联。全部30原输出是 Root 的完整核收范围，本 agent 不把六件窄读取冒充再次读过所有轨迹和流。新 runner 前后各读取完整 RESULT 与 MF，并核其字节、metadata、41项原输入、编译器、三个原 case、五条 command 和原 artifact 首末事实；新 RESULT 仅保存明确提取的事实及完整 pin，不重复嵌入旧原件。

PEN_PLAN 的 future_* null 是预留绑定接口的原声明，不是覆盖当前事实。实际有效父绑定在 AUTH.trace_parent，已按正常发布原件填好四项；新 point AUTH.approved 仍为 false、source_publication 仍 null。本包不可直接派发。

## 独立目录与物化

建议的新 root 为 /home/qian-qi/.cache/ndu-pen-point-isolated-282018167c22-v1。Root 审阅并批准后，create-only 物化 source_v1 的八个 payload 与 SOURCE_FREEZE.json，共九源 / 2,168,780 B；AUTH 为独立第十文件。run_v1 不得预先存在，单次入口自行建立私有 workspace、vendor、cargo_home、target、tmp 和全部输出。现有 trace、Native35 与 Golden 源、target、cache 均不写。

SOURCE_FREEZE 原 pin：10449 B / 24c4ea48709f58eb043a3289a157eaf0d491af9a4ce3eaf2067fbe1950b6bed7。四 bundle 中01、02、04与 trace 原字相同；03新增两文件并附着两个模块。原 bundle schema 作为已审字节容器格式沿用，实际内容的完整新集合由新 PEN_PLAN/workspace_after 逐项绑定，不把旧格式名当作旧源身份。

Root 仅将 AUTH.approved 改为 true、source_publication 填本包真实正常提交；核保留的 trace_parent 四项与公开原件，再把完整批准 AUTH 的 SHA 填 REQUEST.root。保持同一请求/key，不重放任何 terminal，不因 launch unknown 改发替代 key。

## 源码差量与编译

原真实三 crate 源树从178件 / 1,930,018 B变为180件 / 1,954,659 B。176件不变，两个既存文件只加原批准 hooks，另加 point module 与 point integration test。两个二进制 fixture、所有原 Cargo.toml 与 Cargo.lock、24 archive / 2,210,471 B 原字相同。

原 trace 的 --locked --offline 已实际成功，新阶段仍强制自己的 --locked --offline，不静默改锁。原 ci-test/default features/opt0/debug/profile 与完整 current compiler before/after 门保持。旧三 trace qualification 不重跑；第二个新测试内部的一次完整 trace 只是已经前置计费的参考调用。

三 Python 相对已冻结 trace 父是16 hunks、+124/−124，已逐字正反重构。原 need/pin/stamp/boot/put/read/no_ancestor_configs 七函数保持原字，Owner 四模块保持原 pin。没有新进程管理器或库替身。

## 五条原 Owner 命令

| 步骤 | 命令名称 | 上限 |
|---|---|---:|
| 原 Cargo 编译唯一 hcsn_pen_point integration target | compile_real_pen_point | 420 s |
| 同一真实 binary 完整 list | pen_point_list | 10 s |
| point_full_eight_rows_preserve_words --exact | pen_point_case1 | 30 s |
| point_early_emit_retains_prefix_and_stops_work --exact | pen_point_case2 | 30 s |
| point_budget_rejections_and_failed_head_preserve_account --exact | pen_point_case3 | 30 s |

共用 work540 s 剩余期限，收尾至580 s，外层 H600 s；8 GiB / CPU200，新 run 树2 GiB。真实 Cargo JSON 必须给出唯一成功 build-finished 和精确源路径的 integration binary。list 必须恰好三个全名；每个 exact 必须1 passed、0 failed/ignored、2 filtered out，不接受空过滤或跳过。

全部 argv/stdin/stdout/stderr/receipt 保留。kill/drain/wait/ECHILD/process-group-absence/双 EOF 与 returned/persisted receipt bytes 沿原 Owner；assertion ok 或退出0单独不足以通过。三例、五 Owner、首末输入/编译器/全源码/vendor/配置/artifact 及最终 H 都成功才是新资格。

## 费用与观察范围

43输入角色在两端全读：31原固定外源、八payload、freeze、AUTH、两份真实父原件。父两件共82,087 B，两端164,174 B，在原8 GiB/200,000 I/O读帽内。bootstrap正常15读；固定字节 2,273,136，再加批准AUTH和15个超读预约字节；原4 MiB帽不变。

Python写帽1 GiB，受控metadata8 MiB，五Owner预留5,570,560 B，其他metadata剩2,818,048 B。每个archive膨胀与全tar成员帽不变。完整新树meter最多96次、每次20,000目录/60,000普通文件，只有活动target非strict瞬时消失可记账；准入和收尾strict。2 GiB域不含另列的九源/AUTH，也不是全机独占free保证。

POINT_WORK_PLAN 给出源码条件工作账：151次新API调用；157完整点、1次部分投影失败；25次decay；28次付费head；3,769 projection FMA、7,536 table FMA、13,440 readout FMA、8,160新增boundary有限字检查。hit ln/exp/expm1依实际hit分支，各≤3,768；其余copies、标量运算、校验、view/events、分配、loader、编译/Owner/IO另有成本，不填零。

十五维计数由被冻结Rust测试在进程内逐项断言。该测试源码不把逐调用counter导出stdout，因此本入口实际 primitive dump 保持 null；条件工作计划不是观测日志。意外失败时仅保存实际输出、已完成case与原Owner前缀，不能倒推未打印的失败内部费用。

## 点状态语义与限制

start已经知道全部16输入字节，并借用原真实模型；refine只推进一个真实点，预先保留未来一次Emit的费用。Emit用 sum/8 与 last，执行24次除法与480次FMA，随后关闭；不以sum/k替换。观察view不能回灌或重置session，模型不可在session中替换，失败不恢复预算。

三个测试分别固定八行完整结果逐word相等、同一固定行在k=0/1/4/7提前停止与独立付费head、预算/关闭/非有限算术失败边界。额外96有限字boundary可能比原完整predict更早报错，已在原接口合同中明确；不宣称所有异常路径与旧函数完全相同。

这次资格不认证新的任务质量、utility映射、物理价、实时收益或全局NDU最优。source-only作者没有执行模型、exp/log、Python/AST、Cargo、测试、H、宿主写入或ref操作。原 trace 实际成功与本包未来 point 实际结果分列保留。
