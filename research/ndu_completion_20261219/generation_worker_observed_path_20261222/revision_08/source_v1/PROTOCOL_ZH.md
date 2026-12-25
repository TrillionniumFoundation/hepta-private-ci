# Worker warm v8：显式新主机 runtime epoch、同一 v6 生成域

## 1. 实际范围
本包只交源码、完整身份、精确差分与一次请求模板。作者零 H、Cargo、AST/import、模型、host/ref 写入。Root 唯一装配与实际执行。
原 v6 H 1a2acd38444-d253-25d05 真实 exit 1；原六 profile 测试通过，第二条 worker-host compile 被 retained_failed_root_unchanged 结束，returncode=-9、wait/ECHILD=true、group_absent=false。不把已有六 PASS 计入新运行。
原完整 RESULT 为 4019941 B / 6072960c53356779ad19a3db1379f817b5a4015b69d5d567022899f0c7a47e24；OUTPUT_MANIFEST 为 1629 B / b695dc2ecf0510827ab653a67c5aa4b538bd21175dfd7e9b743066da32f1ea63。
原 meter 的净少 144 entries、238420420 B 不是逐项删除清单；无逐路径身份就不能归因。v6 全部原源/失败保留。

## 2. 精确路径与写域

| 域 | 固定路径 | 本轮行为 |
| --- | --- | --- |
| 新 source/transport | /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v8 | Root create-only 物化；执行只读 |
| 当前 checkout | /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/checkout_v1 | 原完整 10460/110331776 B 表首末核，零复制 |
| 原生成 cache | /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/dependency_run_v1/cargo_home | Cargo 使用；原 2268/343508292 B 输入首末核 |
| 原生成 target | /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/target_v1 | Cargo 增量构建；保留 canonical 路径 |
| 新 evidence/tmp/logs | /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v8/validation_run_v1 | create-only 输出；不写旧 evidence |

主入口不调用 copy_parent 或 dependent_cache；不另起 target/Owner，不下载。原复制函数保留为未调用历史源，不冒充本轮 copy_complete。
Cargo 的正常指纹/cache 语义仍是工具链前提；没有独立证明所有既存 object 的源码因果。真实命令、实际 artifact、执行结果及最后全 SHA 都必须保存，不将 warm 等同于已编译通过。
旧 v6 的 source、transport、validation 输出、dependency manifest 完整受保护库存首末相等；checkout 另按完整原表核。无法读取的目录必须原异常拒绝，不能静默跳过。
warm 首批 onerror 缺口由 FIX01 的三处最小后继修复；旧首批原件仍保留，最终 freeze 只消费修复后的三 SHA。

## 3. 同一次准入和关闭
新 AUTH 只允许 Root 填本 freeze SHA；另绑定原 v6 H/RESULT/MF/freeze、v7 失败与实际诊断所确定的新 runtime epoch。模板含 v2–v5 与 cadence 的原实际身份，不包含任何本轮通过断言。
原 dependency authority 从固定旧路径及固定 SHA 原样验证；不接受新 transport 替换这些原依赖。历史 actual_parent/COMPILER_PROFILE、原 1278 cache、v2–v5 原失败、35 cadence 成员的首末门保持；当前 installed profile 按第7节明确的新 epoch 严格首末核对。历史 10453 基线树沿用末端整树身份检查；本轮实际编译的 v6 10460 树另做完整首末核，不把旧冷复制中的基线树前置扫描说成本次仍已执行。
warm_state 从实际 v6 RESULT 取得完整 100 原 source pins，两遍全文核；从原 manifest 取得全部 12 成员，追加 manifest 本身、原 cache manifest、FINALIZATION_FAILED 及旧 AUTH。
FINALIZATION_FAILED 与旧 AUTH 先检查真实保存语义，再以本轮首次完整读取的真实 SHA 固定；没有声称作者预先持有它们的历史整件 SHA。所有 pin、当前 metadata 与费用写入 RESULT。
受保护遍历最多 512 文件、1024 目录、每遍 64 MiB、单件 32 MiB；未知文件直接拒绝，目录读取错误直接传播。旧 evidence 未读/改变、目录不完整、输入不匹配均不能进入成功。
原 v1 2268 输入首末只读；v6 cache 同 2268 输入首末 content pin，以及原 pack 双名称/无配置门保持。全局读帽继续计费。
新结果中 warm 的 before_complete/after_complete 和 protected_after_equal 必须真实成立；任意关闭错误沿原 first-error/cleanup 路径转为失败。无旧结果回填。

## 4. 当前进程、磁盘与时间
原两次有限 /proc 算法同时包含 v6 和 v7 精确 unit/root，阶段是 before_warm、before_compile。可见 cgroup 未读或无效、精确 unit 命中、可读同 UID 旧 root cwd 命中均拒绝。
同 UID cwd PermissionError 只记录 unknown/coverage incomplete；不提权、不读 env/cmdline、不 kill。Root 的六 unit 两 scope not-found 观测没有 ControlGroup，不能猜路径或断言全机无 writer。
每次完整 meter 覆盖旧 assets、v1–v5、保留 v7、活动 v6、新 v8，共九根。v1–v5 和 v7 本轮首个完整样本后的 metadata 不变门保留；变化仍拒绝，并保存 count delta 与前后 digest，exact_changed_paths=null。
总 20 GiB；活动 v6+v8 整根合计 12 GiB；构建前 free>=12 GiB。原 assets 2 GiB、每根 30000 目录/100000 entries、600 次扫描尝试保持。
从 v6 第13次完整样本推得 old assets+v1–v5 为 8411142062 B；加 12 GiB 后距 20 GiB 尚有 178792530 B。这只是同一保存样本的算术，尚未包含其后产生的 v7/v8，不是当前容量或完成保证；当前九根样本才用于本次容量门。
仍是最近完整样本的完成时刻+10 s，共享 cadence；每命令新采样/最近来源分列，零新返回时本命令 peak=null。回调使用该命令真实 deadline。它不是原子磁盘配额。
H1800 s/4 GiB/CPU200，work1680 s、final1760 s、两 Cargo 共享1500 s；时间均上限。借用各30 s、runtime/memory各60 s、audio list10 s/run30 s，全部受剩余 work deadline。

## 5. 原十命令与四十项
六 profile、一个真实 worker-host integration+lib no-run 编译、四个 rustc borrow 命令、runtime、memory、audio list/run，总十条命令。
案例仍分 original17 与 audio23；完整名称/判断使用原 FIXED_CASE_PLAN。default features、Cargo.lock、Rust 工具字节、Owner 生命周期代码、receipt 精确 JSON 字节门和 finish snapshot 门不改。
memory 与 audio 消费同一次真实 lib-test；integration 不能冒充 lib artifact。原两条非 test rlib 门、test artifact manifest/source/profile 门和末端 artifact full SHA 保持。
任何一组失败保存真实已观察案例、未运行项、原 argv/stdin/receipt/两流及成本；不续第二 H。历史 proc6/finish5/copy3/receipt8/cadence6 不重跑。
这些是 worker/借用/内存/文件协议资格；即使本次40项通过，也不等于音频模型实际执行、physical MAC、decoder/full law 或 HIA whole backend 已完成。

## 6. 完整源和费用
固定运行 payload58+freeze1，共59件；bootstrap 加原独立7723 B Owner 共60次，仍4 MiB/64读帽。
外部固定身份56项，当前 source+freeze+external 共115；warm 另外完整核原v6的100项。这两个计数不混用。
原 Python read8 GiB/200000 calls、write1 GiB、累计 metadata8 MiB、输出1 GiB/256件保持。新增只读费用进入同一 IO，不增加总帽，不保证最终编译日志一定装得下。
map只物化59个新小源，不复制原 checkout/cache/target；实际 AUTH 与运行输出另由 Root 创建。旧 source/RESULT/manifest/未知 group 状态不改变。

## 7. 显式新 epoch 与完整 current 快照

v7 H 1a2ad0c387d-d253-262d4 的原 40 项全部未运行；完整 RESULT 1186251 B / da8f5311c56f941c02542f918df75af586a1ae64b3f268333c7c2d664ed6b4da 保留 first_error=original_installed_compiler_profile 和 cleanup compiler_after。
原 MF 120 B / d05facb159d585b633cade75329ada9e2048b517220233878c5301d0fe314b4c 与原 v7 freeze 原样固定。后继 retained_v7_failure 首末消费原 RESULT/MF，不把后来的 profile 代填失败瞬间。
诊断 H 1a2ad1b1c9f-d253-2643a 的六原件 217720 B 已完整核收；两 current 原字均 64682 B / 76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4。
诊断显示七路径 metadata 的 42 个叶差及 libc.so.6/libm.so.6 两个内容 SHA 差；这不是纯 metadata 变化。完整 ORIGINAL_PROFILE 仍为 c4e9afcc…历史源，未改为新内容。
HOST_RUNTIME_EPOCH 固定六原件与原 H/pins；compiler_epoch 逐项核完整 manifest/诊断成功条件、两 current 原字相同和44个唯一叶差，并从原profile完整重建新profile。
旧 actual_parent 原样返回 historical_compiler，必须等于诊断 ORIGINAL_PROFILE。新 expected 只来自上述实际 current；不把旧 profile gate 删掉字段后冒称通过。
原 build_profile 和97路径/5manifest/7fixed的 TOOL_PLAN 字节不改。每次 before/after 都调用同一原 reader 并比较全 schema/路径、aliases、metadata、bytes、SHA 等全部字段。
完整返回的 before/after profile 先存 RESULT.host_runtime_epoch.snapshots，再 require 严格相等；主异常和收尾异常分别保留。内部未返回时仅保存真实未返回/错误/IO，不补造部分 profile。
外层 source_identities 对诊断六原件和原 v7 RESULT/MF/freeze 都做首末整 SHA。本轮成功必须两个 current returned=true/equal_expected=true；任何改变仍失败。
附加 evidence 读取照原总账计：诊断6件三遍653160 B；v7 RESULT/MF四遍4745484 B，加 v7 freeze两遍40806 B和计划/源码。两 current snapshot 尝试上限仍2次、原每次2 GiB帽，未增加 compiler 调用。
两完整 current 对象写入原 RESULT 受原8 MiB累计metadata帽；最终真实写盘/readback/完整inventory必须通过。不保证任何未来日志或系统输入变化仍可准入。
新epoch仅覆盖声明的安装输入；不是全OS/动态loaded closure证明，不是恢复旧环境，不是更改系统库。所有40项仍必须在本轮新命令/实际产物下完整通过后才可报告成功。
