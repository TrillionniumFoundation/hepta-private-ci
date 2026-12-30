# 根唯一执行顺序

唯一 task/key 为 `ndu-four-modal-allocation-early-bounds-colab-29c21622-v1`，ROG 源根为 `/home/qian-qi/HeptaRuntimeTasks/ndu-four-modal-allocation-early-bounds-colab-29c21622-v1`。不修改旧 R1 host 或旧 340 cloud namespace。

1. 根审完整 entry、private metadata、collected reader、官方协议 pin、原 R1 数学/资源与外部 installer。使用 delivery 的 create-only `NORMAL_INSTALL_SOURCE.json`；成功后完整核源码、AST、mode0400及全 ZIP。此步不是数学运行。
2. 根据实际审阅填写 `ROOT_REVIEW.template.json`：只把 passed 和四个 flags 改为 true，carrier_source_manifest 填交付完整 manifest pin，其余字段必须原字语义相同，actual_execution 仍 null。用该完整原 JSON 替换 `NORMAL_PRIVATE_METADATA.template.json` 的 stdin；保全未填与最终两份 normal。MAKE_PRIVATE 全源前后核，只发布两件 private manifest，不调用云或数学。若根没有批准，不可把模板当 runnable normal。
3. 根按正式 qiqian CPU 评估/账号权限与当前可用性审查后运行 `NORMAL_PLAN_REQUEST.json`。该 normal 指向实际 installed `COLAB_ENTRY.py`、生成的 PRIVATE_MANIFEST、原 `private-ml-cpu600-as16g-art96m-v1` 和 private CPU600 flag。18 个显式 artifact 固定列出；官方自动加2 attestation。完整计划必须匹配该 source/inputs/account/task，不能沿用旧225/340 actual。
4. 根仅提交一次 `NORMAL_EXECUTE_REQUEST.json`，保存原 normal、start/status/log、平台唯一提交与分配身份。unknown 只观察原任务，不自动新key重试。实际是否完成、owned runtime 是否释放均只能来自平台原件。
5. 完整收集 `NORMAL_COLLECT_REQUEST.json` 的20件 artifact，总帽96 MiB。保留 full cloud stdout/stderr、原 collection 状态与 owned release。任何失败/缺片不进入数学成功消费者。不要只拿 CARRIER_STATE.passed 代替平台生命周期证明。
6. 根把20件原 artifact 放入新本地同目录，保留原字。填写 `NORMAL_READ_SAVED.template.json` 中 `--artifacts` 的实际绝对目录及 `--state-sha256` 的实际 CARRIER_STATE SHA；没有真实值时两字段保持显式 null。该 normal 与 source manifest、固定新输出 `saved_once_v1` 相连，其余 args/key/资源不变。运行原 saved checker 一次，不重跑 producer。保全全部 RESULT、SAVED_REQUEST/PROCESS、full saved stdout/stderr、独立数学 RESULT、READ_ORIGINALS.zip。
7. 根最后联合审阅 cloud normal/attestation/owned release 与 saved-only 完整结果，再决定新实验的资格。包内 `root_lifecycle_admission`/actual 槽继续 null，直到根另写实际准入。八案 HOLD、原条件性标签和科学范围都不得由载体自动改变。

所有传输使用工具实际 `stdin` 字段，不使用历史 `stdin_text`。计划、执行和收集是现有官方 CLI，不新增 cloud wrapper；collected reader 只做原件关系和原独立数学 checker。formal normals 在 delivery，源包内没有带自引用 manifest 的可执行模板循环。
