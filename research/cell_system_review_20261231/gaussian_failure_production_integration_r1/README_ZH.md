# Gaussian 原失败终态：实际资格与生产合入 R1

## 行为变化

原 worker 的失败终态现在可以在原 Cell owner/journal 中持久结算。只有同一次原 Child 的实际 wait/reap、原请求/执行文件/静态库身份，以及有效原时钟都成立，才生成独立 tag9 失败记录。完整正常帧仍走原正常返回路径；取消请求、kill 已发送、缺少输出或只有 PID 均不足以结算。

失败记录保留原 checkpoint，revision只推进一次，清除该已确认终态的 pending；CPU/RSS 未测值保持None。原 journal 持久化与 witness 确认先于 worker 完成态释放。重开、lost witness ACK 和同 operation 重试继续使用原记录，不再发起计算。该记录没有业务 action、模型采用或自动重试权限。

## 原次执行及独立核对

唯一原 run53272484401 / attempt1 / job164976212182，由控制提交09c20fd3eb39a3ad547df581594abcb3d72dcfc2触发，基线256a033050fbd04d9d1f5143819140c8757b4ec8。所有GitHub步骤、19条原命令、unit与原cgroup终态都成功；完整工件154997137 B，SHA256 76a46334eff41aaf754b5a62fc33bf166a68c492f82570330f2c4a63d33565de。

实际通过34项精确选定Rust测试：Neuron23项、worker host11项，另有4项Python注册检查。完整清单799=34实际选择+763过滤+2 ignored，不能把799写成通过数。本门不重新声称Current120旧全部测试或旧2395项已运行。

本次重新执行正式native-selfhost构建，193模块+2平台组件；B1/B2/B3均产生627843 B的同一compiler，SHA256 515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a。原产品包127381619 B，2371成员/2370 payload的完整SHA及CRC通过；包括实际480498896 B worker与15704 B故障注入SO。两个test ELF保存了完整前后身份，没有保存完整ELF正文；这项限制保留。

独立保存件reader只执行一次，RESULT记73444检查，保存OUTER时73446，最终stdout含后续保管检查73448；这是同一进程的递增计数。实际外层退出0，保存的原输入和reader前后未变；没有新编译、测试或native。根端另独立读取GitHub run/jobs/artifact authority、全文审查reader与63711 B生产差异，并核对源父像。

unit原始CPUUsageNSec、MemoryPeak均为[not set]，保留未知；不能把文件字节或控制资源上限当作实际峰值。原控制器墙时1655.959210505秒，不能用来推断每个科学算子的延迟。

## 精确源码范围

49文件胶囊组成是32原文件不变、11修改、6新增；实际生产diff只有17路径。初次fmt在12路径产生48307 B格式差，lock/fix/final随后0变化。实际候选保留Current120、Gaussian43和现有HIA注册/锁；完整HIA源相同，最终阶段复用的是本次刚构建的正式结果。

合入使用实际fmt_final的49份内容。相对基线的完整差异、49份末态与43份父像、精确allowlist、原fmt差及资格摘要一同保存。每次更新main均用当前父提交和非强制expected-SHA；并发HCSN/NDU研究增量原样保留。

## 资格边界与下一步

两项新增host测试实际覆盖固定allocator-null导致的SIGILL，以及原spawn后调用方drop、真实清理和原clock失败恢复；它们不证明自然OOM或整台主机冷恢复。原held leader/进程组观察不证明任意恶意后代的逃逸隔离。未知终态仍保留pending，未以猜测生成失败成功记录。

下一增量是原File/witness的完整当前帧及前驱source-pair导出，其6源/4项结构测试在本次failure49之外；随后才能把完整先验迁移、选择及采用绑定到真实源状态。ACT生产typed bridge也独立资格化。本门本身不授予Gaussian迁移、业务采用或RSI净收益。
