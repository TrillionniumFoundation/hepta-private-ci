# Affine NDU V3 实际工程门与唯一格式后像

## 实际结论

正常 GitHub run 50522088206 / job 155889493249 已完成成功。产品 source 固定为 8dc51c187491cdb2c154389ac04361c04db5a2d4，tree ed7ad570ecce057e78f918a2880f5d89c860c831；event 为 47a3bc4692cbfb5b8693bb1f83620d0963d62ba6，format/history base 同为 bc7ebc950fca2f5078a646975758d7dfb5c17eee。完整归档原字和 gate receipt 共同支持 gate_passed=true。

本次 JUnit 实际为 177 个 testcase：177 成功、0 failure、0 error、0 skipped。原 nextest stderr 也写 177 tests run、177 passed、0 skipped。38 个 required 测试各有唯一成功 XML 记录，并逐项对应本次冻结源的函数定义；新增 saved multimodal tree 数学步测试真实运行通过。本结果不借用此前 176 个测试结果，也不等于重新运行原媒体、模型或 codec。

## 原件与纯数据核验

原 ZIP 是 2,234,098 B，SHA256 39330b6e3cf45135af8dc925ce54e84a1c094f2659ac73627f6478c029ddb20e，正常 create_blob 已返回 9b1dbc797f2fead92aab8ef14d7a4754961c2545。620 个唯一正常相对路径、8,755,465 B 解压正文全部 CRC 与本地原字一致。gate manifest 的 614 项精确覆盖其声明空间；外层 workflow 元数据另外逐字核对。

独立 6,554 个纯数据谓词全部通过：74 个产品/依赖源 pin、2 个工程源 pin、50 个命令原 record 及 100 个 stdout/stderr、五阶段 74 文件快照、XML/38 required、workflow/source/event、原保护行与唯一实际 patch。验证器只处理字节、JSON、XML、文本和 ZIP，未 import/执行归档代码、AST、Rust、模型或新 CI。

原 test→fix→fmt 顺序和 1200/600/120 秒单命令窗口保持；完整 command deadline 2040 秒，command replays=0。所有 50 个已记录命令 completed、exit 0、group_absent=true。资源字段按原回执范围保留，不把其转换为新增硬件、累计 CPU 或生产授权保证。

## 被测字节与格式后像

before_test、after_test、after_fix 三次快照均保持全部 74 个源 pin 原字且 patch 为空。after_fmt 和 final 只改变 codex-rs/hepta-ndu/src/affine_yz_step_shadow_tests.rs：

- 被测前像 d46dbf15278330df6e77e51725106a6a51cc8109，18,753 B。
- 实际后像 e245bddc92e7eaf5532705b95228c933dacb581d，18,776 B，SHA256 bc51a3b411ecf342231550539d8ebb476c303396925bc759cd542c98eb9cdce7。
- 原 patch e56459246cfd5f90fdb03a8856bd790d13deb0df，858 B，SHA256 9fb451f714c1200ddddb4b4632a03d4f87fce274e7ace46d915d4c516234d05c。

唯一 hunk 把 right_fee 中 FixedQ32::from_raw 的 268_435_456 单参数换成多行并加合法尾逗号。/*raw*/ 注释、Measured 包裹、Q32 的 1/16 数值、求值次数及全部断言保留。独立精确单替换正反均恢复完整文件；control 的窄 peer 53dd324850fd0a5cbaf58f222b4e8b55791d37ec 同样只核此源差。

原 helper 的 protected_lines 比较没有放松，三允许 Rust 路径在全部五快照均保持该比较；归档 Rust 路径始终未物化，无 untracked 或其他写入越界。回执明确 final_worktree_clean=false、patch_requires_review=true、postprocessed_content_tested=false。177 成功对应 d46db 被测源；e245bd 是经过静态审阅的实际格式后像，尚无针对后像的新测试。

## 交付边界

完整 ZIP 保存全部 620 原件；主要 receipt、JUnit、manifest、stderr、workflow 元数据、最终 snapshot、patch 和完整后像另以原字 Git blob 保全。小型独立报告 69017eec920b6829b3ff7867ac241be1af97190d 与完整检查 284e558f58e6477ef145a57999a08e24db11a163 给出复核入口。Git 二进制写入 SHA 已与独算 Git SHA1 一致，本交付不冒称额外完整二进制 fetch_blob 回读。ROOT 在实际应用后像前仍需正常 fresh 前像比对；本 agent 未改 tree/commit/ref、未触发 CI 或 H 进程。
