# Canonical audit: goal accounting, filesystem watch, and PTY lifecycle

固定 canonical 快照为 `85f378d4738b655294ff3b31647a2817ba87232c`。本次接受 16 件全文语义审阅：watch 2、PTY 2、goal 12，共 172,591 字节、5,064 行。固定清单进度从 1,688/3,898 增至 **1,704/3,898**，尚余 **2,194** 件；这不表示最新 main 全仓审计完成。

## 与 NDU 目标直接相关的结论

GoalExtension 已接实际 token、turn/tool、idle 生命周期；其账本按未缓存输入加输出 token、整秒墙钟累积。它能提供宿主使用观测，但没有给这些量标定统一 utility 价格，也不是原子神经调用前的持久费用预留。

Cell 已有原生推理延迟、排队年龄与内存/字节测量。共享 encoder 每次请求调用一次，再向多个 Cell 共享特征；模型不重派不代表恢复准备和编码免费。下一步应把原始模态解码、共享编码、规划、验证等真实阶段接入既有 InformationCostJournal 语义与真实持久 owner，保留未知价格拒绝及未决恢复规则。

已精确定位 Cell 原生失败被随后费用写入或 pending 读取失败覆盖的局部问题；其最小双错保留候选另行冻结和验证。本次审计不把设计当作已实现，不改变费率、模型、权重或正常执行权限。

## 执行与输出生命周期

filesystem watch 的 pending write-ack 取消问题已有独立审阅源码修复 `f53a41051dd887d3fb80f0c4458bb70a7fc9e472`。正常 Rust 验证已经开始，结果在独立运行收据中报告。

PTY 的 request_terminate 保留排空读者，terminate/Drop 请求取消 I/O；发送终止信号不等于观察退出、双流 EOF 或持久化完成。局部 write-complete ACK 也不等于最终客户端或业务确认。完整 caller 范围保存在 WRITE_ACK_CALLERS_ZH.md，没有借本次审计更改 sender 协议。

## 接受依据

Root 逐件核对完整包成员字节和 SHA，读取语义说明与读范围，检查每个范围连续到 EOF，再独立获取全部 16 件固定 canonical 原文件，比较完整文本、Git OID、size 和 SHA。三批余集按精确路径逐次删除，依次为 2,208、2,206、2,194；支持文件重读和修复差分计零新增覆盖。

`originals/*.json` 保留原提交包的完整 UTF-8 文本与原 byte/SHA，提取后可恢复每件原文件。支持包 state/runtime/goals.rs 只有指定范围语义读取，完整原文保留不等于全文语义信用。全部静态审阅与集合比较均不计科学运行、模型前向或 Rust 测试 PASS。
