# WeightCode V4 最终封装差异核验

本页接续 OFFLINE_TRANSPORT_REVIEW.md 的初始版本记录。原七文件数学包、
初始运输审阅记录以及 V3 supervisor 已冻结字节均保留。这里仅做静态读审、
字节/AST 检查和 compile-only；模型、数组推理和云执行次数均为零。

## 精确身份与差异

| 最终对象 | 字节数 | SHA256 |
| --- | ---: | --- |
| cloud_template.py.txt | 11680 | 6ac7cc9a40d2b3bcf0c9378ac72b839ed67dab24dbcc6e32ddd1e36447dfd931 |
| cloud_task.py | 85359 | 851d26d755d725017bd1a5c483f8bf872133058f4e7b25d568a882e25e15c6a7 |
| TRANSPORT_PROTOCOL.md | 4053 | 9588584a23f4fe970e7b670c529ecd9d70e3b18984c257cf921632a9f2452a26 |

最终模板相对已读 pending 模板
399ceb88121f65eb662523809ac75d7e926416ddb027fc45275375452faf8b56
只有一处 58 字节增加：outer TimeoutExpired 分支在 kill/wait 前立即写
descendant_cleanup_unconfirmed=true。逐字节替换检查为真。
因此之后的一秒 wait 再次抛错也不会遗漏“清理未确认”状态。

最终入口六个嵌入字符串的全部字节均核对；把它们替换为原占位符后，入口
与最终模板的 AST 完全一致。入口 compile-only 通过，未执行其顶层代码。
cached driver、原科学协议、原源码 manifest、V3 supervisor 及其协议 SHA
均不变；仅运输协议补充真实失败历史、监督和输出保留边界。

原科学 driver 再核：去掉缓存块与单个 CLI 参数，恢复旧 replay 全部字节。
最初十个输入中，父代理此次有意更新的入口、模板、运输协议单独列出；
其余七个输入仍与初始哈希一致。原四个上游审阅源码同时核回 Git blob SHA。
原七文件数学包的 manifest 仍为
fcea1e55ebebc7b19a3067e13c11914811e4172ec87a82abe59d5fdd69508f14。

## 最终科学调用链

补读原上游 examples/replay.py、evalkit/scanskill.py 和 metrics.py，
身份见 OFFLINE_FINAL_CHECKS.json。replay_session 在执行前核 base identity、
原记录 child identity、固定程序文件 SHA、session limits，并核 stage 的
model/spec/forward/experience；完成后从实际 derived patch 应用得到 child。
SCAN 上游执行原程序一次，之后才做固定新旧读出。

metrics.rows_right 对二维标签要求每行至少一个非 IGNORE 位置，按所有标注
位置同时正确计算 exact match。独立 driver 的 np.all 公式与之相同；driver
没有另写“每行非空标签”拒绝，但它在同一固定数组已通过上游 readout 后才
执行，因此当前调用链继承了该前置条件。这不意味着该公式可无检查推广到
任意其他数据。固定五臂的份额、忽略位处理和原判据未改变。

原 program 的 300 秒限制经 replay_session 的 PROGRAM_WALL_S 默认值传入；
外层总预算及 supervisor 可能更早中止整个任务，该中止必须记失败。原 patch
limits 和 8 GiB program 配置未被放宽。原论文数值是否复现仍须等待实际
完整产物，不能从这份静态检查推出。

## 两个初始 blocker 的处理

进程监督使用固定 V3 源和四项单次控制结果，只有专属 supervisor 直接/收养的
子进程可成为信号目标，成功需终态 ECHILD。原 program 的独立 session 不再
被错误当作 replay group 的成员。outer emergency group kill 本身仍不是
descendant cleanup 证据；最终模板现在明确先记录未确认状态。

归档同时覆盖 wrapper、result/artifacts 和 result/upstream/runs，保留原程序
在正常复制前失败的原始输出。实际容量遗漏逐项列明并使 complete=false，
没有为维持成功而忽略原件。最终收集过程仍可能遇到磁盘/进程被外部终止等
OS 故障；这属于应保留的任务失败，不是任意环境下必产出收据的保证。

最终静态审阅未发现新的 dispatch 阻断。该判断只适用于表中固定字节和
已声明的固定来源程序，不是任意代码隔离安全证明或 Kaggle 实际环境证明。

## 成功与解释仍须分开读取

后续读产物时必须同时检查：准确入口和协议，缓存/测试身份，实际 child，
paper_match，driver 原退出码，supervisor complete 与 ECHILD，外层 complete，
原始程序记录和遗漏清单。complete.json 的 complete 字段可能先于最后的
paper mismatch 异常写入；provider COMPLETE 也只描述运行状态。

即使有限公开数据的复现通过，也只支持该已训练 checkpoint 上固定结构编辑
及消融结果。没有新的独立泛化样本、BP 同质量完整成本对照、全输入保留证明、
生产 owner/currentness 证明或真实用户净收益证书。源码、缓存和失败准备的
成本不能从后续报告中消失。

