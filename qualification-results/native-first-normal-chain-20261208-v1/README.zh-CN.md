# 第一次正常入口：真实执行后在训练解析处失败

状态：`FAILED_OR_PARTIAL_ORIGINALS_RETAINED`，不是 A 闭合，也没有采用。
实际源码为 `1439aaae42f135aeef9a34d19cad0c0dffe1866f`；实际任务
`1a255e4191d-e37d-1c7de`，冻结 config SHA 为
`fcbf131590e7abb63ad363b1feff4a59181e6d7056372b52bf6ed867ff3626f9`。

## 实际发生与未发生

- CREATE 和 PROGRAM 已完成；原程序执行返回 Ok，goal_error=false。
- 已发生 2 次真实 Qwen forward、313 prompt tokens；原特征进程计时
  45.985135308 s、服务计时 32.796357199 s，均保留在完整原件。
- TRAIN 在请求 JSON 反序列化处返回
  `Error: invalid type: map, expected f64`。原请求中的 0.25 和 0.01
  是 JSON 数字；内部 tagged enum 与 arbitrary_precision 的浮点缓冲
  兼容问题由后续 b593cb1 修复，不能回写此次失败为成功。
- 0 梯度步骤、0 新拟合、0 publish；gradient 和 next-task 目录不存在。
  cold restore 与下一任务均未运行，独立科学样本数为 0。
- 原命令墙钟 75.315623661 s，退出 100；源码前后未变。

此前 wrapper `1a255e3b76e-e37d-1c7d5` 因读错 config 键
  authority_lifetime_ms 而在创建输出或子进程前失败。其 0 调用记录
  与修正后的实际执行身份分开；此次真实失败的 namespace、grant 和
  执行目录均不重放。后续若执行修复版，必须新身份、原任务字节和
  原生产时限，成本同时保留，不将新执行称为旧操作恢复成功。

## 原件完整性与可复核边界

原执行目录共 119 个文件、1,865,337 bytes。5 个 private.seed 留在
原 owner 的私有完整包内；公开包收录全部 114 个非密原件和索引，
共 115 个成员、296,484 bytes。`ROOT-READBACK.json` 记录逐成员
size/SHA 验证，且确认未导出任何私有签名密钥。

- 公开包 SHA256：`2394e4ba2304383cd64b3de89e43b8624f59ce831704db23b501be269de55cdd`。
- 公开索引 SHA256：`b0b5356d3ff190a841a77e772cb1b4389e18ecfb767a7f0ca0330bae6ba0ab6d`。
- 原训练 stderr 为 39 bytes，SHA256
  `e28317f08cd8e8e512b14687c73b861cdef2453dc55a01234bea540072ab3f4f`。
- 原 gate RESULT 为 2,026 bytes，SHA256
  `c45bbfd04ea31fd13d13a8f9353b79b7ac5f1c160eb202528cf0bd18a6ba19e9`。

归档任务 `1a255eea0f2-e37d-1c87f` 的已记录区间 1.1121140108 s，
不产生新 forward、拟合、执行或 cohort。完整公开原件可以证明实际
执行到哪里，不能把留存完整性换算为学习收益或系统级通过。
