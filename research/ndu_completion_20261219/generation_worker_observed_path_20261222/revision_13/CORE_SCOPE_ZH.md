# v13：只替换音频测试 fixture，重新运行完整 40 项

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
