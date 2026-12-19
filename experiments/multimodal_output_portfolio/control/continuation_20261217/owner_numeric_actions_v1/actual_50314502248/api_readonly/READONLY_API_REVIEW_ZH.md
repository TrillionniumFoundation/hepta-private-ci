# Numeric 50314502248：API 与原 job log 的有限验收

实际读取 run、jobs、artifact metadata、完整 56,198 B job log；未下载 ZIP、未 H、未运行代码/测试、未修改 refs。

- run 50314502248 / attempt 1 / event push；event SHA ec0641520121f5678eb5eceb7f51f823edf0f46a，tree c846987cff0c13f02ddd7192752d6b570b1c3b25；API completed/success，updated 2026-12-18T16:20:52Z。
- job 155200965685 numeric-crate；checkout、Python/just/nextest/Rust、测试后 fix/fmt、平台收件、artifact upload 的 step 均 completed/success。run_created_at 不当作实际 CPU 或 test 开始时刻。
- job log 实际 checkout 2bc2d45；NDU_EVENT_JSON 完整声明 source_commit 2bc2d45fb1d138c76a51160e2e8d8b911242f66b、format_base 9f5538c6c9cde5299f5b08eb1cde040168e143a7，独立于 event head。
- 16:20:46.4494150Z 原输出：gate_passed=true、tests_passed=true、fix_exit_zero=true、fmt_exit_zero=true、postprocessed_content_tested=false。
- 当前所读 job log 没有真实 JUnit 总数/逐项详情，也没有六条 owner numeric raw 内容。64 项是冻结门期望，尚不能冒称本次已独立读取全部 64 项及各 numeric 字段。
- artifact 17244393289，ndu-owner-numeric-engineering-50314502248-1；API size 1,501,252 B，SHA256 21d9ee125d13ecddbe3b6adbe61947e90fc99f53f6adaa0f76b9d2402bbca2ac，expired=false；平台上传日志独立同 size/SHA/ID，声明上传 358 files。这不是本次已检查 ZIP 的 CRC/358 成员清单。
- check-suite ID 135976534688 来自 run API。通用 fetch 的单 job 与 check-suite/check-runs endpoint 均被当前接口以 400/INVALID_ARGUMENT 拒绝，原件保留；未改凭据或路径尝试规避。正常 combined-status 工具返回 statuses=[]，不能解释为 CI 失败或等价 check-run payload。

后续 Root 正常取得 ZIP 后应核完整源针/原三命令与组清理/JUnit/六 raw 行及 fix/fmt diff。成功测试只属于固定 2bc 源；后处理内容未测试，不能借给 6c3bc stage2、fc6733 stage3、8335 process-memory 或新 private binding。

workflow_run.original.json 与 workflow_job_logs.original.txt 保存工具返回的完整内容字节；其余 *.tool_response.json 是对应 MCP 结构化原返回的确定 JSON 保存，不冒称未经转码的 HTTP body。
