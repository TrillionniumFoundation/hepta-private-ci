# 数值准入加固：原始 Rust 验证与独立复核

开发日期：2026-12-22（America/New_York）；主机原始时间按原样保留。

固定父 a09f6a410113eea200c5d4651d1c61d8dc7e0fea 上七文件候选完成 scoped test → fix → fmt。
原始 234/234 测试通过、0 skipped：Bellman 67、NDU library 161、MP1 binary 6。
十项新增覆盖严格学习器取消/容量边界、坐标约定重复转换拒绝、白化区间和舍入边界。
Root 对六个 H 操作、完整日志、六段带版本传输、七个最终文件和正反向补丁执行 154 项核验，全过；没有重新执行候选。

严格学习器沿用原始容量和取消边界；原始协方差 Z 不得当成白化系数再次逆变换。
白化转换采用向外区间，仅在能确定同一个 Q24 舍入值时返回唯一结果；未解决边界不冒充零。
fix 仅将测试最后使用的 profile.specification.clone() 改成 move；其余差异为格式化，全部差异已经人工阅读。
本七文件补丁没有 Cargo、BUILD 或 Bazel lock 变化。

第一次只读 capture 因 git status 的 60 秒子进程期限失败，原记录保留。
明确后继 capture_v2 调整只读采集的有界期限，未改源码、未重跑测试；成功取得最终完整源。
fix 的一次日志读取 MCP 超时保留，随后从原偏移读完同一个 job，没有重启。

本记录限定于 a09 上七文件候选；与当前 F32、Riccati、counted-law、decoder、费用账本的组合验证另行进行。
测试是受控数值和软件协议案例，不证明自然四模态训练、解码质量或全局最优。

ACTUAL_ORIGINAL_UTF8.json / SOURCE_ORIGINAL_UTF8.json 保留完整原件与 pin。
ROOT_REVIEW.json 含逐项结果；ROOT_VERIFY_BODY.js、HELPERS_BODY.js、APPLY_PATCH_BODY.js 可重查保留字节。
