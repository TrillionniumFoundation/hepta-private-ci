# 原生 owner 数值链：实际工程结果与六条严格参考

## 结论和源码范围

固定源码 [2bc2d45](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2bc2d45fb1d138c76a51160e2e8d8b911242f66b) 的数值工程门实际通过：64 项测试、0 失败、0 错误、0 跳过；test → fix → fmt 三阶段 exit 0，46 个原命令全部 completed / group_absent。
随后，冻结的独立接收器只读取该次原输出，对六条 owner point 重建来源关系并计算严格经验 CE 区间，6 / 6 完成且通过。
这是固定终端经验分布、真实 Rust owner fixture 与独立参考之间的数值绑定闭合；不等于全模态训练、总体最优或生产采用。

- [实际 run 50314502248](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50314502248)，job 155200965685，attempt 1。
- trigger commit ec0641520121f5678eb5eceb7f51f823edf0f46a；实际 source commit 2bc2d45fb1d138c76a51160e2e8d8b911242f66b，tree 47eaea665f2917afa2353f642ddc8a6366f343d9。
- [原执行回执](execution_receipt.original.json)，152,216 B，SHA256 7f222f07182426ff0bc753b16c5411e5b40cab063bd6054249a96352ea86fef1。
- [原 JUnit](junit.original.xml) 的真实 64 个 testcase 已逐个检查；五个新增 controlled/numeric 测试各恰好出现一次。
- 较新的 completed-work、Agentd observed fit、process-memory 与私有 update binding 不在该旧 source 的覆盖范围内。

## 完整原件接收

[原 ZIP](original.zip) 共 1,501,252 B，SHA256 21d9ee125d13ecddbe3b6adbe61947e90fc99f53f6adaa0f76b9d2402bbca2ac，Git blob 218f418361d8720d5828bf8d02a77e2e44dfee38。
358 个原成员、5,702,132 B 未压缩内容已全部读取并核 CRC / size / SHA256 / Git identity：352 个 manifest 成员、manifest 本身和 5 个外层平台成员。
两个 workflow metadata 的原 SHA 行分别复核；所有 46 个命令的 stdout/stderr 与原记录一致，32 份 source pins 在测试前后字节未变。
[ROOT 接收回执](ROOT_ARCHIVE_RECEPTION.json) 和 [独立接收程序](receive_original_artifact.py) 保留完整成员身份。
API / job log 原件单独保存在 api_readonly/；其审阅发生在 ZIP 接收之前，故其中“尚未读取 JUnit”等字段是作者当时范围，不覆盖本次 ROOT 验收。

工程门自身 pre-publication wall 为 42.878886512 秒，父进程加已回收子进程 CPU 为 40.890697 秒。
test 32.377447605 秒、fix 9.233772039 秒、fmt 0.214887142 秒；这些不是整个 GitHub 排队、toolchain 下载或全部工作时长。
父子 RSS 是各自观测峰值，不能相加为物理整作业峰值。

## 六条原始数值与严格误差界

原始分布来自同一真实签名 ledger fixture：read 有收益 (-1,+1,+1)，abstain 有 (0,0)；continuation 为正零。
参考概率由 count/N 精确确定。read 的最大余数 Q32 字只作为来源字段核对，未用舍入后的概率替代经验参照。
每个 action 都覆盖三种真实 eta 位字；第二项是 F64 0.7 的精确有理数 3152519739159347 / 4503599627370496。

| eta | action | 严格 CE 下界（向下十进制显示） | 严格 CE 上界（向上显示） | Rust 原 point 绝对误差上界（向上显示） |
|---|---|---:|---:|---:|
| 1 / 1024 | read | 0.332899211411 | 0.332899211412 | 2.22033183658e-16 |
| 1 / 1024 | abstain | 0 | 0 | 0 |
| F64 0.7 | read | -0.00329301838457 | -0.00329301838456 | 1.28923692150e-16 |
| F64 0.7 | abstain | 0 | 0 | 0 |
| 16 | read | -0.931336731959 | -0.931336731958 | 7.25534349004e-18 |
| 16 | abstain | 0 | 0 | 0 |

表格只把既有精确分数按 12 位有效数字向外显示；完整分子/分母见 [verification.json](reference/verification.json)。
三个 read 的 F64 点均位于极窄的参考区间之外，但绝对误差被上表严格上界覆盖。这不构成接收失败，也不能伪称 F64 与精确实数相等。
三个 abstain 恰为零。因区间严格分离，在该固定两 action fixture 内，低 eta 选择 read，另两种 eta 选择 abstain；这一排序不依赖忽略 F64 误差。
它验证风险厌恶改变终端选择的数值链，没有推导自然数据总体收益、动态多步最优或神经参数全局最优。

[原六行](numeric_observations.original.jsonl) 从原 just test stderr 重新提取，并与 [原行位置](numeric_observation_locations.original.json) 的行号、字节偏移、原行及 JSON 片段身份逐项相等。
接收器重建全部五 pair、每 action atom/count/source、全 model、contract/target、owner binding、原 point output 和 observation 摘要；两个 ID 框架的不同长度前缀也分别保留。
这不重新验证 ledger 签名；其运行来源来自固定真实 CI 原件，独立六行自身不能授予 owner 权限。

## 独立参考实际资源与范围

使用先前已冻结的 verify_owner_numeric.py（dd623a18）、owner_numeric_frames.py（7824946c）与 empirical_entropic_interval.py（e51a06cf）原字节。
只有这次真实六条输入触发六次 enclose；旧区间 verifier、Rust、训练、随机采样均未重跑。
实际总工作为 120 个 exp Taylor 项、8 次平方、1,152 个 log 项；原分数界未调宽。
[执行回执](reference/EXECUTION.json)：exit 0、无 timeout、组已退出；子进程 CPU 0.230695 秒、wall 0.278701755 秒、报告 max RSS 15,597,568 B。
外层实际设置一核 affinity、CPU 5 / 6 秒、wall 10 秒、address-space 128 MiB、单文件 256 KiB。
[stdout](reference/stdout.original.txt) 为 77 B、stderr 为 0；完整 verification 为 26,511 B，SHA256 2e32df8b64abede7ca02cfce95b78b18b41b2296f47f157040b80fdc84e86525。

真实 typed owner point、经验参考与错误上界的内容关系在本六条上闭合。
tilted weight 的原 F64 位字和原 sum 仍保存；当前没有独立 tilted-weight 误差上界。
population_error_bound 仍缺测，production_numeric_bound_modified=false、candidate_accepted=false；这次接收不修改生产采用权限。

## 后处理与当前分支

原 fix / fmt 总共改变四个文件，完整原差异保留为 [POSTPROCESSING.diff](POSTPROCESSING.diff)。
其中 controlled 两文件已被后续 completed-work 代码升级，不能用旧格式化副本覆盖。
numeric 两文件在当前 866ae342 的前像与原测试源码相等；ROOT 审阅实际格式化差异后，仅采用这两份原最终字节。
[采用记录](APPLIED_POSTPROCESSING.json) 固定前像和后像；postprocessed_content_tested=false 保留。
下一次包含新 Agentd 接线的完整固定源码工程门会验证当时的统一版本。
