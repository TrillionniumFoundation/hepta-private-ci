# 取证与源级推导的实际格式门

HeptaRuntime Pocket4 job `1a2a3732844-d253-13ccc` 实际执行仓库 `just fmt`，cwd 为 `codex-rs`，exit 0。十个新文件与格式前清单逐字相同；346 个既有 tracked/untracked 脏路径的内容、类型和 mode 均保持原样，未产生范围外的新脏路径。

`FORMATTING.json` 是原完整回执；`evidence.tar.gz` 保留八个原文件，包括 formatter 请求、stdout/stderr、前后 Git status 和两个完全相同的 346 项身份表。归档 43,136 B，SHA256 `cd68d3c52b11ea2c1f96cab9950d8d2c21879c0046f2de86cc2386031a0e5f92`。root 逐成员核验 size/SHA，并与本地十文件输入清单核对。

该门覆盖 `composite_currentness_v1`、`mem_library_provenance_v1` 与 `main_integration_v1` 的精确声明文件。研究 Markdown/JSON 和原归档可能不在仓库 formatter 的选择集合内；记录的是命令真实执行及字节保持，不宣称额外 lint。没有运行新 Rust、native、VM、oracle 或科学实验，也没有格式后重跑测试。
