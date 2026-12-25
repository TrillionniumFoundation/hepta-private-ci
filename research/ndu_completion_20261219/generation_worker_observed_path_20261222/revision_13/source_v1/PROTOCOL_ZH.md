# Worker v13：实际 v12 树上的音频 fixture 后继

本包仅源代码；actual H、编译及测试均为 null。原 v12 H1、6 项真实 PASS 与其余 34 项未运行保持。v13 要求同一新运行的 40 项、10 条原命令全部成功，不拼接旧六项。

## 实际父与唯一树变更

固定父 source 是 v12 final 3bdbc594ebd2c74e04375e7bc0f8a0e804c33a2e；实际原件位于 057585a687714f6458f57ede9808cd7e4c5a400a 的 revision_12/actual_v1。完整 RESULT 4,646,628 B 和 PATCHED_TREE_MANIFEST 1,782,434 B 已按 ORIGINAL_PARTS 全字节重建并校验整件 SHA；未将 JS 解析后可能舍入的大整数重新序列化为原件。

compose 保留原 commit 3681dd297fe6b30b1bd27ca13b20e4d78c5ab655 的 SOURCE_SELECTION/MODULES 和原 v6 树检查。向原完整 mapping 加入已存在 MODULES，并代入 v12 已安装的 6,810 B observed_path_tests.rs 后，必须逐项等于实际 v12 tree：10,461 文件、110,391,927 B。MODULES 与宏都只读、完整内容/metadata 首末相同，不再应用 +34 B 宏。

同字节 warm_state.admit 在 compose 返回后立即执行 tree_identities(inputs.TREE, EXPECTED, deadline)，再检查 ancestor config、原输入和 protected snapshot，完成后才返回。worker_build 只能在该返回之后调用 apply_fixture，因此保存清单和总数不能代替本次全树检查。

唯一树写入是 codex-rs/hepta-infer-worker-host/src/audio_text_completion_tests.rs。新增独立 audio_text_completion_tests.split.rs，直接复用已审 14e63d690b1dbc5c9071b5381ff65b74705948c6；历史 AUDIO_OVERLAY.json 和旧 fixture payload 原字保留。原 4 hunk patch 逐字嵌入 raw bytes 常量，先核 2,592 B/SHA，再以原 exact_patch 重建并核候选全文。原 create-only 备份/临时文件、fsync/rename、完整树回读与失败残留保留。没有新 Owner、自动回滚、全机 writer 排除，rename 前观察不声明原子 CAS。

新树仍 10,461 文件，唯一 +274 B，总计 110,392,201 B；全树通过才保存 PATCHED_TREE_MANIFEST。由实际父静态派生的预期 manifest pin 是 {"bytes":1782434,"sha256":"9722fa942810e83d1297474ab2b87359d876594a6129d2d63c793f6472bd4b48"}；这不是实际执行输出。

## 失败证据与费用

retained_v12_failure 首末各完整读取 RESULT/MF 并核 pin、13 成员集合、123 source 首末相同、两条实际命令、已完成 warm/epoch。每次只保存 ≤8,192 B 的精简事实与文件 metadata，不把完整 RESULT 重复嵌入新结果。v12 两命令的真实 wait/ECHILD/group_absent=true 只描述其自身；历史 v1/v5/v6 false 与 /proc cwd 覆盖不完整保持。

增加 v12 retained root 和精确 unit；总 15 根，active 仍 v6 生成域＋新 v13。原 20 GiB aggregate、12 GiB active、12 GiB 最低空闲、4 GiB RAM/CPU200、H1800/work1680/final1760/共享 Cargo1500、8 GiB read/200000 calls、1 GiB write、8 MiB metadata、600 完整样本帽全部保留。

native 从 63 到 64（63 payload＋freeze），仅新增独立 fixture；外部从 60 到 63，仅增 v12 RESULT/MF/tree。source 首末身份 64＋63＝127。bootstrap 1 freeze＋63 payload＋1 原 Owner＝65 次；4 MiB byte cap 不变。入口同时核两集合基数、调用上限和实际 65 次。

新增历史原件的正常读取：source 首末三原件、失败首末 RESULT/MF、compose 一次 tree，共 23,940,758 返回字节，都计入原累计门。新 compile_resources 三阶段正常读取共 114,269,940 B，其中包括完整 10461 树读取；这个全量数包含一次上述 tree 原件，不能再重复相加。全树的唯一 7 B symlink 由 readlink 单列，不冒充 regular read。

该 helper 正常写入 1,819,452 B＝18,372 B 原 fixture 备份＋18,646 B 临时 fixture＋1,782,434 B 新树 JSON。新树 JSON 进入累计 8 MiB metadata；备份和临时 regular bytes 进入原总写帽与磁盘计量，临时文件经 rename 成为同路径 fixture。原树末次复读、其他源码/结果/命令流及失败部分均另按原机制实际计量，不能把这些局部数当总任务费用或完成保证。

## 不变范围

worker_inputs.actual_parent 全函数与 worker_build 的 env/Cargo/40 项执行块逐字同父。无安装、GET、缓存隔离重放、cold tree/cache copy、feature 删除、模型执行。HOST_RUNTIME_EPOCH.new_root、SOURCE、RUN_ROOT 和入口均显式指 v13；六份旧 epoch 证据与 97-path 当前完整 profile 比较不改。

八父文件合计 30 hunks +255/−70，已分别正反零模糊重建。原 fixture 44 字段/顺序/12 测试的等价证明沿用已发表 audio_fixture_split_v1。encoder8、thin4 与 Native per-step provider 不属于原 40 项。本包尚未派发。

## 固定执行顺序和请求

当前根为 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v13；source_v1、transport_v1/BUILD_AUTH.json、validation_run_v1 都位于此根。原 v6 checkout_v1、dependency_run_v1/cargo_home、target_v1 保留原 canonical 路径。Root 仅填 AUTH 模板的 source_freeze_sha256，并把实际 AUTH 全字节摘要交给请求。新 AUTH 和 SOURCE_FREEZE 不构成已执行许可回执。

1. Root 完整物化/读回当前 64 文件和新 AUTH；入口 65 次 bootstrap 先于 import。
2. 全 127 source 身份；SOURCE/RUN_ROOT/OUTPUT 与 freeze/current AUTH 相同；完整 v12 与更早失败/repair 证据准入。
3. 原 actual_parent、六份 epoch 原件、97 项当前 profile 和原 owned cache；有限 /proc 观察及第一次完整当前 15 根扫描。
4. 暖 v6 原源码/受保护证据与2268 cache；compose实际 v12 tree，宿主全部10461字节通过后才替换唯一 fixture。
5. 新 fixture 全字节、全树、manifest 保存和读回之后，原六个 profile 测试先运行；再一次 worker Cargo no-run。
6. 原4 borrow、4 runtime、3 memory和23 audio；integration、lib-test和rlib分别核身份，memory与audio使用同一次真实lib-test。
7. 所有已开始的原件、runtime、cache、protected、完整后态tree、AUTH和artifact复核；历史原件事实/metadata首末相同。
8. 原 JSON snapshot/raw byte 回读、完整输出inventory/MF、最后严格全根扫描。任何首错或cleanup错误都使最终失败。

原10命令的 argv、默认features、Cargo.lock、--locked --offline 和原Owner生命周期不变。30秒borrow、60秒runtime/memory、10秒audio list、30秒audio run仍受共享剩余期限；原 audio 23 名称严格匹配，不能把别的prefix测试计入。

## 原机制的具体范围

r2/r3消费真实完整结果、日志和两组六名metadata；原1278 owned与原/暖2268全SHA、固定10pairs及nlink门继续核。offline、旧repair成功或当前metadata不能推出Cargo未来不会新增别名；after门仍必须真实通过。Root 在本 H 期间不向已固定 retained/repair 目录追加归档。

新增精确v12 unit后，原有限/proc观察为14unit、13root，PID4096/entry8192/每次10秒保持。cwd权限拒绝继续为unknown，不读env/cmdline、不把观察包装为全机无writer证明。原历史group_absent=false不由本轮not_found或terminal改写。

当前 epoch before/after 全对象先保存再比较，97路径及6证据均固定；原 historical profile 与当前 profile 分开。若系统库/metadata再次改变则真实失败，不能删比较项继续。

输出包含原fixture备份、完整新树manifest、真实command argv/stdin/receipt/stdout/stderr、epoch快照、实际RESULT/MF及可能失败记录。固定最多256文件、总输出1GiB；累计JSON8MiB、总写1GiB，已发生partial/exception费用保留。首错与cleanup分别记，任何后置错误都不能被已通过的局部案例覆盖。

完整旧预算和依赖证据保留在 SOURCE_BINDINGS.json、原 ORIGINAL_VALIDATION_PLAN.json、ORIGINAL_WRAPPER_PROTOCOL_ZH.md、SOURCE_FREEZE.json。下面的固定数字是本轮条件，均由原运行门执行：

| 项目 | 上限 |
| --- | ---: |
| H / work / final | 1800 / 1680 / 1760 秒 |
| 两次 Cargo 共享 | 1500 秒 |
| RAM / CPU | 4 GiB / 200% |
| Python读取 / calls | 8 GiB / 200000 |
| Python总写 | 1 GiB |
| 累计 JSON / 总输出 / 文件 | 8 MiB / 1 GiB / 256 |
| bootstrap / reads | 4 MiB / 65 |
| 全根 / active v6+v13 / 最低free | 20 GiB / 12 GiB / 12 GiB |
| 完整scan / 每根目录 / entries | 600 / 30000 / 100000 |

15根为原assets1、retained12（v1–v5、v7–v12、一个共享repair根）、active v6与v13。第一次完整当前样本建立retained基线，其后必须一致；扫描仍非原子配额。64物化件是13本轮新/变更与51旧payload复用；最大payload仍845871B。任何历史大小估计不是未来完整输出上界，8MiB门超出必须失败。

实际成功还需新整数exit0、complete/durable/terminal/双EOF、40精确本次PASS、10闭合命令，以及所有原门与完整新输出。即便满足，也只是固定worker/Rust/文件协议资格，不是音频模型或全模态训练执行。
