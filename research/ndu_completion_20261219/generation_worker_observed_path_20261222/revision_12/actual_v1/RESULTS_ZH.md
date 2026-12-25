# Worker V12：保留六项通过与编译失败

原始 H 1a2ae4441ed-d253-28524 以 exit 1 完成，stdout/stderr 全量 EOF 为 393/0，输出 complete、durable、terminal 均已确认。

原定 40 项中的前六个 explicit_profile 测试本轮实际通过。随后 compile_real_worker_host 返回 101，完整 1,478 行 Cargo JSONL 含一个 error：audio_text_completion_tests.rs 的 44 字段 json! 根对象触发 json_internal! 递归深度上限。其余 34 项没有运行。本轮不能报告 40/40，也不把历史六项合并计作后继一轮通过。

Root 已接收并核验 OUTPUT_MANIFEST 的全部 13 件原件与 manifest 自身，总计 8,314,225 B。RESULT、编译 stdout 与完整 PATCHED_TREE_MANIFEST 以无损 base64 分片保存；先按 ORIGINAL_PARTS.json 重建并核字节及 SHA256，再读取原始 JSON/JSONL。其余小文件为原字原件。

123 个输入源码/保留路径的前后身份相同；当前树清单含 10,461 文件。observed_path_tests.rs 已是此前获授权的 6,810 B 宏修复后版本；audio fixture 仍是 18,372 B 父版本。warm 完成，新增网络 GET、cache copy、source-tree copy 均为零，cleanup_errors 为空。

下一轮仅对已定位的 audio fixture 作结构拆分，保留字段、表达式、原测试与资源帽，沿真实末态复用活动 checkout/cache/target，再执行原 10 命令、原 40 项。不得重复已完成的 +34 B 宏改动或 r2/r3 cache isolation。

本轮验证没有完成物理 MAC 或实际多模态 decoder 的验收；相关 blocker 仍保留。
