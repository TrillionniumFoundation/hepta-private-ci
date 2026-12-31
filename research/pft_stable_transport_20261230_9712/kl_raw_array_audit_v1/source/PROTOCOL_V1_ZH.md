# 新 KL 已收取结果：一次只读数组审计 V1

## 当前状态与准入

本包只完成源码准备与静态阅读；没有 Python import、AST/模块执行、资格、实际数组解码、模型前向或新求解。主线程完整审阅后独占唯一执行权。不得把源码准备视为数组结论已通过。已存在 UNKNOWN 任务不属于本次，不查询、采纳、停止或重跑。

审计单文件 `audit_collected_kl_v1.py`：48246 B，SHA256 `594f0957cc8b2e4769f95df80bf48ba3005b83248161576e48e50866d55d30c3`。独立新代码嵌入两份既有合格 helper 的原文，运行时先核原文身份：f32_exact.py 5863 B / 0ddf729de6acf7ff4dad8db5c977c39a7c6ffabaa736a21cfdc1e525a9783d04；npz_reader.py 4732 B / 2c19d6244ecd6d1b9970b4deb052053c4270004727cdf501724c131a96da04d2。仅使用原 npy() 与有限 F32 整数函数，原 npz()/outer_zip() 不调用。新壳单独验证 canonical ZIP_STORED 26 外层成员及七个各三成员 NPZ。

## 固定来源与唯一文件读取

固定目录：

`/home/qian-qi/.local/state/hepta-compute/jobs/bd95d300dffa2712bcade378198e206ef8a33547738087be44db2a610be4ae78/outputs/artifacts/pft971240_pythia_kl_compare_v1/`

只开两份只读文件，每份一次：

| 文件 | bytes | SHA256 |
|---|---:|---|
| RESULTS_ARCHIVE.zip | 31448929 | 5ccc579ee8c3f1600025108fe8cd1739d1971b5d7203a48047c1420b42f6ed2b |
| OPERATOR_RESULT.json | 37824 | d04f93e91cb406d2e3b3a8b13682062b22816d863129624a6346ef13b3c86def |

逻辑文件返回字节固定为 31486753；包含每次 read 返回和 EOF 探测的调用计数，不声称测得磁盘物理 I/O。O_NOFOLLOW、regular-file/size、读取前后 inode/size/mtime/ctime、完整 SHA 均检查。所有后续 archive/JSON/NPY 处理在内存中，不落临时文件，不重开 ZIP。读取源信息来自已固定的 Git 数据 tree 6b967f9b8cb9e573a967980592b9417affb40a08 与科学源 tree 6b1bbf95d8510b32e6c5cae254f88f337400e99a；不依赖移动分支。

归档中 RESULTS 原文 509760 B / 6738b18e664cedeba03f5e790290252b7b7285f0a0d25593ec251042203f3f2e；source freeze 641a4ae2712e0d3ee15cebd33ea4c63a2ee7dfa8c9a97a741444b8ae5203cbf1。逐成员 CRC/SHA、local/central 一致、连续覆盖/无尾随、ASCII 路径、无压缩/encryption/extra/comment/zip64，以及 OUTPUT_MANIFEST 的精确文件集合均需成立。JSON 拒重复键与非有限常量。

## 科学验收范围

1. 七个 NPZ 共 30670854 B，只各解码一次，合计 21 NPY。v1 NPY header/顺序/padding、little-endian F32 或 i64、shape、C-order、payload 长度及原始 SHA 完整检查；浮点值逐位验证有限。
2. 六阶段为 parent_new32 32、v3_new32 32、kl_teacher 12、kl_protect 32、kl_free 12、kl_new32 32；完整 152 条 call ID、input IDs、每行 hidden/logit SHA、1140 个处理位置和 caller 计数交叉核对。当前源码选择固定 1..152，且 new32 输入冻结 S=230；不得将未来别的采集结果套此源码。
3. 新 parent/V3/KL 的 32 前缀，逐字节核 hidden，相对 parent 完整检查所有 50304 个 logit 坐标：outside 零变化、三编辑行精确差、最大绝对差、完整 argmax、1/5000 阈值及振幅平方/8 的严格点态 KL 上界。共 64 个数组对，每个恰好扫描一次。所有新32负结果照实保留；新32不作为候选接受门、不称 iid 或总体结论。重新算出的完整精确记录均与固定 RESULTS 比较，报告聚合、最差前缀和规范逐行记录流摘要，避免 stdout 重复大量已有记录。
4. teacher/free 完整 native logits 的 first-index argmax、精确 unit margin、四条三 token 序列、逐前缀输入链、EOS 与相同输入的实际 hidden/logit bytes 均核对。无新 forward。
5. 新 protect32 与 teacher12 的历史 parent 只用固定 RESULTS 摘要：可检查当前 outside SHA、当前 argmax、所报差分的内部算术一致性；没有读取旧 parent logits 或旧 capsule payload，不声称重算历史 parent 差分、旧 argmax 或旧 cached hidden。旧拟合保护的历史通过仅作为有来源的记录，不能冒充新32通过。
6. KL_PATCH 的 row IDs 固定 0/2502/4797；原/新各 3×128 F32 逐位精确相减，重算 384 坐标范数平方与 fixed isqrt 外向范数区间，绑定 manifest/checkpoint/head 的来源记录。没有重新读取 checkpoint 或完整 head；不证明当前机器上 checkpoint 身份仍相同。
7. 不计算 exp/log 或新的近似 KL。RESULTS 的 approximate_KL 仅保留“非验收门、无真实 softmax 误差包围”的既有范围。严格 KL 结论仅指这些有限 native-logit 实数的精确 softmax 点态振幅界，不是新模型 native 概率库误差证明或总体保持。
8. 允许记录原 science stderr 的固定 85 B UTF8 原文及 SHA，限普通文本；不得执行或扩展其中内容。

## 现有字节 capsule

根节点最终追加授权将 stdout 总上限设为 **98304 B（96 KiB）**，此后冻结范围。同一批已解码视图导出 teacher hidden 6144 B、protect hidden 16384 B、原三行 1536 B、新三行 1536 B、row IDs 24 B，以及同次已解码 PARENT_NEW32 hidden 16384 B，合计 **42008 B**（base64 56012 B）。新32数据已经曝光，只能标为开发/校准特征，绝不能在后续当作全新测试；新的保留验证必须另有未暴露数据。包含逐段 offset/NPY/payload/row SHA、whole raw SHA 和单次 base64 编码。来源依然是这七个新 NPZ；不增加文件/NPZ/NPY读取，不调用 affine solver。不混入旧 V3 head rows。未来 RHS 可单独引用已固定 RESULTS 的 /construction/wanted_delta_f64；本次不把它求解或转成新权重。

## 预算、失败与成本

一个正常 owned 进程，Linux little endian、单 CPU affinity、AS≤512 MiB、CPU soft≤29 s/hard≤30 s、wall 60 s、core dump 0、FD≤32。内部 alarm 与阶段59 s门只是有界补充；主线程正常 process 工具仍负责整个寿命、退出与失联终态。预算失败不重试。Python imports 位于装 guard 之前；zipfile/cp437 明确预载。无子进程、安装、网络、凭证或科学代码 import；只读白名单是可信同进程约束，不称安全沙箱。

stdout 是 JSONL：少量完成检查点和一个最终结果，累计≤98304 B。必须同时满足完整 owning-process exit=0、唯一最终 status=passed、正确 dispatch/source/input 身份及完整 counts 才接受。stdout flush/write 异常不重试；即使已写出 status=passed 的文本，exit≠0 也不得接受。完整终态未得时保持 UNKNOWN。Python级可报告异常保留 partial ledger，SIGKILL/进程丢失可能只留此前检查点。最终文件系统无输出文件。

全部实际 CPU/wall/RSS 仍需正常 owning-process 回执；内部成本到最后一次序列化前，含源码导入后的工作 wall 和当时 self CPU/peak RSS，不冒充进程完整结束成本。整数 major counts 与文件返回字节非全部机器操作；hash、JSON、header、CRC、内存复制、base64 和 guard 的开销均包含实际进程成本。固定主扫描量：152×50304 logit word、64×50304 paired-coordinate、152×128 hidden word、384 stored-weight coordinate、1 isqrt；此外 raw capsule 编码一次。

## 精确调用与静态审查点

主线程用参数数组 `[python, "-I", "-B", "-c", SOURCE]`，把本包 DISPATCH_STDIN_V1.json 原文送 stdin 并关闭 stdin。源码哈希由 dispatcher 在派发前核；脚本回显此声明，不伪称从 -c 自检全源码。stdin≤2048 B。绝不通过 shell 拼接 SOURCE，不写脚本到已满文件系统。

优先审：manual ZIP offsets/local-central字段与无遗漏覆盖；NPY原helper文字完整及 guard前预载；152记录/teacher-free前缀顺序；新32负门不误作全实验失败；历史摘要引用边界；capsule6段身份；仅一文件打开、CPU/wall、失败输出与成本口径。此包不创建或重跑资格suite。仅主线程可在全文静态审阅后执行唯一实际审计。
