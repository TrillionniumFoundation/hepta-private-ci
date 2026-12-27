# CPU 锁与七视频选窗的最小衔接

本说明是冻结源码/模板只读审查。没有执行 CSV 选择、HEAD、媒体窗口、collect、编码或目标读取。

## 字段归属

原窗口 producer 不引用 `prospective_plan_identity` 或 `prospective_encoder_lock`。其顶层 publication/binding 可带额外字段，原整文件 SHA 进入请求并被保存。这种兼容不等于窗口 producer 自己校验了 CPU 锁。

现行 N7 在 `n7_upstream.admit_upstream` 读取真实 selector publication，精确核这两个字段，并核它就是原正常 REQUEST 中 `--publication-sha256` 指向的文件。因此应把两字段放在 **select publication 顶层**：计划 identity 和同一完整 lock descriptor。只把它们放进 binding 不能满足 N7 的该门。

`checkpoint_export` 和各 phase proof 由 `pp_admission` 要求精确键集合，不可给这些内层对象附加 CPU 字段。

## 固定 normal CLI

入口：`/home/qian-qi/HeptaRuntimeTasks/ndu-modal4-prospective-windows-29c21622-20261226-v2/source/run_prospective_windows.py`。

仍用原 codec interpreter：
`/home/qian-qi/HeptaRuntimeTasks/ndu-minimal-codec-environment-29c21622-20261226-v2/first_build_v2/venv/bin/python3.12`，加 `-I -B`。不能将其换成 encoder CPU venv。

共同必需参数：`--phase --binding --binding-sha256 --publication --publication-sha256 --source-manifest --published-commit --output`。仅 window 额外要求 `--ordinal 0..6`；其他阶段无 ordinal 参数、binding.ordinal 为 null。

| phase | 额外输入条件 | 外层 normal 上限 | 独立输出 |
|---|---|---:|---|
| select | 实际 checkpoint_export/freeze，固定两 CSV descriptors；publication 在选择前绑定 plan/lock | 360 s | first_select_v2 |
| head | 完整成功 selection_job：root/job/key/normal4/result/receipt/archive | 360 s | first_head_v2 |
| window 00..06 | selection_job、head_job、旧精确 codec_environment、对应 ordinal | 1680 s | first_window_XX_v2 |
| collect | selection_job、head_job、按 ordinal 排列的七份完整窗口 proof | 780 s | first_collect_v2 |

所有阶段均 desktop、1 CPU、2 GiB、nice15、单线程 BLAS 环境；固定源 MF 为 `afc89ebf1ae501a0c40b4511f447f6c080801fa7907629ef1c0c566e2a632003`。normal key 分别为 `ndu-prospective-seven-{select|head|window_XX|collect}-first-29c21622-20261226-v2`。模板中的实际 commit、两控制 SHA 与真实上游 pins 仍须据实填写，未知值不能通过。

## CPU 字段表

| 位置 | 最小要求 |
|---|---|
| CPU lock | 明确 CPU schema/backend、source MF 9279…、真实 metadata normal4 + originals5、完整 policy；preparation_plan_identity 永久 null |
| plan_pins | inventory_pin、producer_source_pin、encoder_lock_pin、window_rule_pin 四个 path/bytes/SHA；plan 单向指向 lock |
| select publication | prospective_plan_identity = 计划 identity；prospective_encoder_lock = 同一 lock descriptor；原 whole-file SHA 进入 select REQUEST |
| 实际 CPU_BINDING | 同一 preparation_plan_identity、model_freeze_identity、encoder_lock、两 public manifests、28输入；独立 CPU 正常作业 |
| N7 upstream | cpu_actual 替代 gpu_actual；完整 CPU normal4/profile receipt/两归档；不是仅 environment-ready |
| 模态连接 | embeddings 字典按 text/image/audio/video 取值，核 mode0/1/2/3、input SHA、两半 F32 SHA；公共 ABI 保持四项列表 |
| ROG staging | window public archive/normal/transport、CPU两档/normal/receipt、56 公共文件；四 plan pins 和 lock 内九环境原件保持各自声明的绝对路径及字节 |
| 目标边界 | 不进入以上公开运输；G 全产物与独立 R 完整成功后，另行 T 安装35原件，再进入 S |

原 MODEL_FREEZE 的 ROG 路径保持；窗口使用已运输到 desktop 的 checkpoint_export，N7 使用原 ROG export。CPU consumer 支持自己的读回目录位置，未给 preselection lock 内九个原环境文件增加路径改写接口；须在消费机按原路径逐字镜像，不能只运输 lock。

## 已修正的 ABI

旧 candidate 的计划直接 Python equality 会因 tuple/list 被拒绝，已保留 HOLD。candidate_v2 的 MF `d7047ebaa01349efbad659246ab19c67ad6830119765cb5173af2a6ec52c6b0a` 仅加入完整 `parse(canonical(plan))` 比较；不更改科学桥或计划 identity。本说明不授予任何 START 权限。

