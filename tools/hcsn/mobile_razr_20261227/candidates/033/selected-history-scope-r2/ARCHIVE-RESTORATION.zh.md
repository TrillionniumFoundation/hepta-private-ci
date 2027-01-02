# 033 离线源码检查点恢复与追加范围

本次只追加到 root 已审的独立 tree 547bc6cb9d5c3a2a3b6b21d03c7f6a1e53b54388，没有创建 commit 或更新 ref。原 source/scope-discovery.patch（Git blob 10f4222333e33f0db398f2872adb25bd67ade9bc）和 ROOT-REVIEW.zh.md（Git blob 826bbb0202a1c00dd23fb1e304ea12a9b28e0fee）保持。PUBLICATION-SCOPE.md 描述的是恢复之前的 16 源文件子集，保留其历史措辞；本文件说明本次实际恢复的增量。

从已保存的 Library 文件 Hepta_033_Offline_Source_Recipe_Checkpoint_r2.tar.xz（v0，71024 B，SHA256 0c4449d3ed564e00fc4ee748aac479780a33f568dc555c6c48f616488cef4f93）恢复后，完整清单的 44 文件逐项 size/SHA256 全部相符。Library ID 为 libfile_fde3_f-b0dd2eec42fc8191a12c032e7ff46e16_8da960a3c0b48191a74898256d846263；原归档包含 44 文件加清单，共 45 个 regular-file members。没有链接、绝对路径、父目录路径或重复成员。

原 tree 的 16 个源码条目与恢复件的 Git blob 全部相同。本次加入其余 22 个归档原件：六个 product033 封包/独立验证/签名源码、源码生成器、有限检查程序、原 SOURCE-PREPARATION.json 与 LOCAL-RECIPE-CHECKS.json、逐文件 diff、README/依赖清单、exact032 gate 及其 Git 来源、MergeScopeDiscovery.java、恢复索引与原检查点清单。七份明确标作 reencoded 的历史工具响应仍留在完整 Library 归档中，没有冒充原始 HOST RESULT 发布。

原 LOCAL-RECIPE-CHECKS.json 为 3330 B，SHA256 df58a5ea961eb75c31278e345c3cbf1a8c2898e9f74f0c2626fd71229032d598：28 checks / 4 expected refusals，stage=SOURCE_ONLY_NOT_APK_QUALIFICATION。这是此前本地 workspace 的源码检查原件，不是 AI MAX 上的 APK 构建/签名资格；host_calls=0、actual_java_regression_rerun=false。文件原字节未修改，本次也未重跑这些检查。

新增 RESTORE-VERIFICATION.json 仅记录本次 Library 下载、哈希检查、安全解包与 16 个既有源码比较。该恢复记录和本说明是新元数据；没有重构丢失的测试结果，也没有变更任何已冻结源字节。此目录现在包含检查点中的全部非 cache 源码、部署配方和源码检查原件；外部依赖仍见 product033-r2/REQUIRED-HOST-INPUTS.json。

actual032 完整 JAR、签名 APK、原033 donor、原 59 文件 HOST 源包及工具链仍为固定 HOST 输入。原 UNKNOWN audit job 1a2d49df07a-5600-4048 未重派。033 APK 仍未构建、未独立验证、未签名、未安装；手机和模型调用均为 0。旧 Calculator032 资源必须由其原 scope 的真实恢复证据独立闭合，源码恢复不能替代该门。
