# 同一组 2304 个 TT 请求：实际 native / prepared VM 完成

本目录保留 GitHub Actions run **50228551485**、job **154912842019**、attempt **1** 的原件。唯一 source event 为 `0311ac3c18d59994601a6e3aea71bb448e89c327`，事件为 push。工作流、格式化、2304 请求消费、inventory 和上传均实际 completed / success。

## 实际结果

原 1152 状态分别采用 Rhi=20086/1000 与 Rlo=20085/1000，共 2304 个比较记录。每条各执行一次 native 与一次 fresh original VM：native_calls=2304、vm_calls=2304。独立检查完整原 JSONL，并逐条以 BigInt 核原 Q words、原 host 四元组、完整 u64 packing、state 顺序及 native=VM=expected；另从实际不变 VM template 重建全部 2304 个完整 report SHA256，全部一致。

每次 VM 执行 175 ticks，64-bit word，资源字段全零。两个固定 canonical 程序各有一次 prepared factory 准入；factory admissions=2。原 assembly/Core、native build 等其它验证仍存在，这个计数不等于整个任务的完整 verifier 总调用次数。

父 runner 记录 whole elapsed=4.142101357000001 s，aggregate observed CPU=3.7944069999999996 s，child exit=0，group_absent=true。原预算保持 20/21 s CPU、60 s whole wall、256 MiB RLIMIT_AS、8 MiB单文件上限、1核 affinity、nice15。其35输入源、worker12源、原20数据和56 upstream文件前后身份一致；实际加载42个上游模块的身份全部匹配。

`just fmt --base c48dc9df0021443679094df8d0fbedfa1fdf134e` 与其后的 `git diff --exit-code --` 实际退出0。原 formatter 回执明确 experiments Python 不在 formatter 管辖范围，因此不将该入口通过解释为 Python格式化或 Python语法测试。

## 原件闭合

完整返回 job log 为 1,095,090 UTF-8 B。其base64 relay覆盖5原文件共786,659 B；原 `actual_request_results.jsonl` 为722,680 B，u64持续作为原十进制字符串，未经JSON重写。所有5件的bytes/SHA256/Git SHA同时匹配日志原envelope与独立下载ZIP的成员。

唯一上传 artifact=17198943305。原 ZIP 为1,386,552 B，SHA256=`5409fc92d03ecb72eb81579f8637843613dcbf8854ad8851ee262b2e1adbaf24`，完整binary Git blob已实际创建为 `160c20d81c41437493df76db1749ad5d604d0190`。受限只读reader逐件读完170成员、核CRC，展开5,521,626 B；外169项与内107项inventory逐项匹配。

ZIP分块运输曾遇到MCP timeout；原失败回执及部分escrow均保留。随后root顺序取回同version尾7块，与审计方已保留前15块拼成完整原ZIP，再独立核whole SHA256与Git SHA1。该运输问题已经闭合，没有重跑native/VM或原科学计算。原CI manifest中的下载后核验字段保留原false；本目录单独的外部恢复报告记录后续完成核验，不篡改原件。

## 结论范围

这次完成关闭了固定2304请求的native / fresh VM一致性及原资源门。科学 `accepted=false` 继续保持；没有新Q/CDF/LP/RNG/actor调用，没有共享策略更新或全局NDU最优性证明，没有F64物理采样误差认证、自然输出质量验收、全输入backend refinement或公共runtime采用。

旧 run50206482207 的SIGXCPU失败及2069条完整前缀继续按原身份保留。两次运行不是匹配硬件的性能基准，本报告不计算或承诺通用加速倍数。

`INDEPENDENT_REVIEW.json` 为完整逐项审查，`ROOT_REVIEW.json` 是root的独立原件复核。`DELIVERY.json` 给出所有真正存在的Git交付blob；ZIP内成员的Git hash仅表示其内容身份，除交付表明确列出的成员外，不据此声称每个成员另建了单独blob。
