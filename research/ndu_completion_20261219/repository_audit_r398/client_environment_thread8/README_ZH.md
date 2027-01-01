# 仓库全文审计：执行、环境与线程接线八件接合

固定 canonical 基线 `85f378d4738b655294ff3b31647a2817ba87232c` 的正式覆盖由
**2023/3898 增至 2031/3898**，剩余 **1867**。本批增加八个文件、14266 行、
552143 字节；没有把路径搜索、支持片段、上游依赖或测试模块声明算作全文阅读。

| 顺序 | 完整语义审阅 | 剩余集合 |
|---|---|---:|
| 原已接受状态 | 2023 项 | 1875 |
| exec client、accepted、recovery、transport | 新增 4 项 | 1871 |
| environment、environment TOML、accepted environment | 新增 3 项 | 1868 |
| thread processor | 新增 1 项 | 1867 |

根端完整阅读八份语义笔记、三份报告与连续 EOF ledger，并独立核对三个完整包的
51 个成员及三次有序全字段差分。随后从固定研究提交 `9090375f83d40c026b5c7e90205eac5fd4613a6f`
重新取得全部八个完整源码，与包内原文逐字比较。七件与 canonical 基线相同；
client.rs 保留两行新增 HTTP 测试模块声明，生产原文相同，完整差异另存包内。
这不宣称默认 main 或整个仓库已审完，也不宣称根端重复进行了八件全文语义审读。

## 具体结论

实际启动协议在发 EXEC 前登记 SessionState，worker 与 result/ack 保有启动所有权，
按 Arc 身份清理旧状态。accepted replacement 的单一 permit 随恢复过程传递，
所以 unbounded channel 类型本身不足以证明交接队列无限增长。handoff 成功仍只是
交接提交，readiness 和完整终止需要后续实际协议。

发现一个生产可达的资源缺口：StdioCommand 的诊断 stderr 使用逐行 reader，
持续没有换行时，底层 Vec 会跨 BufReader 块累计。pipe 容量、日志显示级别和另一条
process-event 的预算都不限制该累计。修复正沿实际诊断接口推进，保持 stdout 协议，
在大分配前分段排空并明确诊断截断；本报告没有把源码反例写成已观察到的 OOM。

环境源码补齐了这条真实调用链。配置快照先整体校验再启动，stdio 保持惰性；
最后一个旧 Environment owner 释放才取消后台启动，外部仍持有 Arc 的情况不能忽略。
Ready 数据先保存再发布首次通知；重复 Ready 刷新 roots 不产生新的 watch 变更。
TOML 的 Duration 转换已有 fallible 拒绝路径，不重复报告另一处历史 panic。

线程处理新增一个独立双错问题：保存 revert_result 后先传播 reload 错，二者均失败时
前一个 revert 错被遮蔽。后续修复需要保留原一次 reload 行为和两个错误；目前是
源代码确认，尚未执行错误注入。

Hepta 接线中还核实了一个重要反证：冷 resume/fork 的默认 initializer 没有显式 host，
但 qualification contributor 会回退到捕获的 host。不能据前者直接判定资格接线丢失。
真正准入仍依赖 NewTurn、attached input 或 admission identity，以及原 owner/gate。
恢复的 token usage 通知属于客户端状态，不能当作 NDU 费用账本或模型科学验证。

## 已保存证据与未闭合项

完整差分链保留原字段与顺序，最终 remaining blob 为
`595c2c20141476cadc627f51f2692b2610a3c207`：320105 B，SHA256
`d57535e710c4e886702bc0d34ad3550e855574f20e90bcc7977454b59d9e9e70`。
`COMPLETE_EVIDENCE.gzip.base64.json` 包含三个完整源审包、四个原剩集、当前身份和接合记录。

本批没有运行 Rust、H、模型或 provider。stderr 修复、revert/reload 双错保留、原生验证
环境、研究分支新增生产补丁的正常测试，以及真实多模态 encoder/NDU 接入均仍需推进。
