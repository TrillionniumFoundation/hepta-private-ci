# V94 联合 Q147＋8 槽：Colab A 在科学入口前失败

## 实际结论

本次只有一次正常 Colab 提交。原执行与原收集控制器均正常结束，业务为 `COLLECTED`，正式 release 已确认释放其唯一 runtime。**科学 worker 未进入，LP 调用 0、Actor 调用 0、候选 0。** 本次没有决定联合参数家族的可行性；依赖合格 A 的 B 评价未派发。

科学 RESULT 的 `completed=false`、`scientific_result_present=false`、`counts={}`。实际异常为 `ValueError: actual mapped image inode and device`。子进程 CPU 0.619296687 秒，按实际进程起始时刻计墙钟 0.721645968 秒，最大 RSS 127,408 KiB。控制器 exit 0 代表取得并保存了终态，不能替代科学 `completed=false`。

## 失败位置与未知项

冻结入口先导入 NumPy、SciPy 和只含定义的 worker，观察浮点环境，再读取当前进程的运行时文件清单；之后才写科学 INTENT 并调用 worker。本次在清单的映像身份检查退出，尚未调用科学输入解包、特征恢复、矩阵组装、LP 或原 Actor。

原检查要求 `/proc/self/maps` 中每个具名映像的规范路径是非空普通文件，且路径 stat 的 inode 和设备 major/minor 都与映射记录相同。异常仅保留这组联合谓词名称，没有首个不匹配路径及分项数值。因此不能据此断言 overlayfs 或某个特定库是原因。`SOURCE_GATE_BINDING.json` 保留实际执行源的字节身份；本次未删除或放松检查。

## 原件与资源闭合

32 项工件、2 份日志共 14,900 字节，均与正式 collector 的 size/SHA 清单一致。28 个 part 全部实际读取：part 00 为 3,354 字节，其余 27 个为空。INDEX 声明的 2 个完整帧 BOOT_INTENT 与 COMPLETION 已逐头、序号、名字、长度、内容 SHA 和边界核验；所有失败前缀保留。

两份官方回执与原控制身份、冻结源 SHA、实际进程、输入声明和真实限制一致：CPU soft/hard 45/46 秒、墙钟 60 秒、地址空间 1 GiB、单核 affinity、nice 15、单文件 4 MiB、NOFILE 64。官方输入回执确认两输入文件在子进程前逐字核验且在其结束后未改变；这不等于尚未运行的科学输入解析已通过。

## 对后续科学的限制

原目标保持为联合 q147＋z8：一次 L1 提议、唯一 RN32 端点、全部原比较/盒/真实 P196 总平方预算 16 的精确检查，原 B49 与表示主体固定。本次没有改目标、尺度、预算或候选选择规则，也没有把先前两个互补必要界当成可行性证明。

Colab 本次被入口身份检查拒绝。后继若使用 configured-host 载体，须以本次已收集、释放、零 worker 的实际状态为前提，另建执行身份与隔离目录；保留全部映像、浮点、资源和科学门。原未执行 fallback 文稿中的“资源发现不可用”与“任何 A 派发前”不符合本次实际事实，不能沿用为已满足的前提。原云执行不会重投，也不覆盖失败历史。

## 输入回执的阶段转换

本次原件另证明尚未运行的 B 准备器中一个来源比较错误：正式私有协议在子进程结束后，把输入回执的 `all_file_bytes_unchanged_after_child` 从 null 改成 true 并按同一 canonical 编码重写。BOOT 保存运行前字节摘要，collector 保存运行后摘要，二者不应直接相等。

按固定正式协议仅反转该字段后编码，重建摘要与实际 BOOT 摘要完全一致。`INPUT_ATTESTATION_TRANSITION_REVIEW.json` 保留协议源、两个阶段摘要和匹配结论。这是后继来源验证问题，没有执行 B 或改数值结果；configured-host 的不变回执合同仍应单独处理。

公开文件只含源码、聚合和摘要；原 checkpoint、状态、私有输入和完整控制身份留在私有证据目录。设备时间戳仅作为设备报告时间，客户端记录日期为 2026-12-20。
