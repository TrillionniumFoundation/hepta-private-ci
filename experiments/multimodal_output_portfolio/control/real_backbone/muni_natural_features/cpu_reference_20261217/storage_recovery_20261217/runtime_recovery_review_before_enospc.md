# 原 19 源码 staging 未知启动：恢复结论

## 已确认的事实

原请求为 `ndu-natural-source19-stage-20261217-v1`，job 为 `1a285340b86-774e-2b4a`，请求摘要为 `8fa5e158ef517b0180ee9b765b045829ac8d112f41c7d17f52537e48588ad7b0`。原启动、同请求观察、两次 retirement 的完整原件已在研究提交 `47b955603370b3bddb0b90b8f8eff6c7235dbc76` 保留。启动与 retirement 均为未知；目前没有正面的 future-launch fence 回执。旧配置能正常读取、stage receipt 未找到，不等于证明历史从未执行。

独立解析原 launch 与 request descriptor，得到相同的 Python `-c` 代码：6,664 个字符，136 个实际换行。它不是把完整 150 KiB 输入塞入一个代码参数的调用。普通 Rust 路径的 `launch_record_with_entry` 把请求 JSON 交给 `run_python_json_with_entry`；后者将 JSON 写入 SSH stdin。远端命令参数仅承载固定 helper，远端 helper 从 stdin 读取 JSON，再把任务输入写入 `stdin.bin`。

因此，所检查的公开基线源码不支持“150 KiB stdin 导致单 argv 上限”的归因。基线源为 `09464736e815940ee4c5bf91d36f6c84a3faee2c`：`jobs.rs` blob `7b9ca9d1c00f31411265c1dc26a18ead79907ec9`，`ssh.rs` blob `35f54b9abb26e3f5c61750766168fa4084117362`。本次没有得到当前已修改 Rust wrapper 全文，不能将基线代码等同于 live controller。

## 一次安装 manifest 读取

唯一新增 H 操作为对已知 Mac 安装路径的普通只读 `read_multiple_files`，单文件上限 65,536 bytes。完整返回 59,857 bytes，EOF=true，SHA256：

`bf6cfcc683f242345a09d3db0637fa064a4c7786e449ba582457273b04170a2c`

完整 manifest 原字节 blob 为 `6d7f164319252753e96f93d44d3623d46625fbee`；完整 H 响应 blob 为 `64a4e47dddbf4a9fb3ce77b339edfdfd8a7e5451`。与原官方观察一致，安装 release 是基于旧提交的本地 successor，保留了 `process_retire_unobserved` 管理扩展。

相关 source SHA256：

| repository 相对名 | SHA256 |
| --- | --- |
| `src/mcp/runtime/jobs.rs` | `5c985d6ee680f128c0d3fcca738bb0c3d60999e2c64bd28e6156ad43de3db57d` |
| `src/mcp/runtime/ssh.rs` | `d9ed9c49b16e31a098f3a3197966ef06e233d3985cb1e33db22e86ce94a9ca91` |
| `src/mcp/runtime/ssh_direct.rs` | `b0f5790c27cc007e8e14bd3253d7bfc47ee5cfe90796bae4e58514e5a7996223` |
| `src/mcp/runtime/launch_retirement.py` | `eaabdc3065ec4650625ff375bbcf9683d16357a42a40f257109d60f3bfe031ef` |

这些键是 repository 相对身份，**manifest 未提供安装源码根目录、各 Rust 文件的绝对路径或源码归档位置**。不能根据 SHA 猜测磁盘路径。本次没有继续猜读，没有读配置/凭据，没有启动 helper，没有证明运行中进程的内存身份。

## 正常恢复入口及边界

已恢复的 15,970-byte retirement helper（Git blob `f56ed2618c0eda7f877ce7716c8dd58c1ff5c641`）与 manifest 中的 SHA 相同。它要求原 job、job_dir、unit、request_digest、host、原 launch_unknown 状态、旧 START 身份及显式历史未知确认。它只允许原 job 最后目录组件缺失时创建该组件，随后在原 launch lock 下创建或重新同步不可变 fence；发现任何 workload artifact 就拒绝。

原 status 报错点正是最终目录组件不存在。该次观察已遍历此前目录；它不保证目录后续不变。retirement 管理 query 不携带原 150 KiB stdin。两次公开 retirement 回执都没有下层异常或 stderr，因此不能从 state 推定磁盘、SSH、参数长度或其他具体原因。

当前正常路径仍是**同一 job/digest 的 `process_retire_unobserved` 对账，或 `process_status` 观察已存在的 fence**。本审查没有找到能合法替代它的第二个公共结案入口。不得改 journal、删除目录/锁、修改请求摘要、直接写 fence、换 key 重放，或把未知写成未执行。即使成功退休，历史仍未知；future-launch fencing 也不自动证明当前进程静止或业务影响回滚。

## 后续源码传输建议

只有原身份通过正常路径得到足够恢复证据后，才准备新的、显式链接前次记录的源码 staging 操作。可将精确 payload 用正常 `binary_write(expected_version="absent")` create-only 发布到任务目录的新 regular file（公开上限 1 MiB），或用 `binary_upload` 分块并在 commit 时校验总字节/SHA。随后只需短 argv helper 打开该固定文件、核 SHA/19-source closure、创建新源目录和 stage receipt。原 19 源码内容、科学协议与科学启动都不因此改变。

这是普通文件传输方案，不是对未知原请求的替代执行许可。未得到 fence 前不执行新 staging；也不把本静态诊断称为自然模型准入或科学结果。
