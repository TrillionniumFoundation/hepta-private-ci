# Held34：实际控制与原件验收

实际运行是 [GitHub Actions 53221554900](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53221554900)，来源commit4d5e241075827be98510dd3c1d0f1f236c02aeec。运行已知exit0，原24项和新增raw10项共34项通过。它完成控制前置条件；真实live152模型接线是后续单独任务。

## 原件与完整性

原artifact ZIP691423字节，SHA256 5898974f115611d5b026a0f3c38efa2b584bf9c2dec81173e8c489433e7093b8，222成员合603117字节。完整可重建编码见 ORIGINAL_ZIP.gzip.base64.txt；先base64解码，再gzip解压得到原ZIP。恢复身份及字节数见 ORIGINAL_ZIP_RECONSTRUCTION.json。

owner最终receipt63464字节，SHA256 dec9c8b1d019656b07804c3ab97b96f7f0d79320ef2deaeb985f83c2e9d8d24c；entry.stdout逐字相同，shell exit为0。208件owner库存409630字节，加最终receipt后与actual目录完整一致。所有源码冻结和前后身份一致。独立保存字节审阅5390项通过，未重跑控制；完整审阅另保存在私有研究归档。

## 控制范围

原24项为15正常返回、9预期拒绝。新增10项实际使用文件、OS pipe、Sink与ArtifactStore，进程终态和清理情景采用预声明double，没有真正helper、ELF或模型调用。新增覆盖非零退出、流超额、局部写入、fsync失败、清理错误、缺EOF、无handle未知与库存拒绝；各abort的accepted_queries均为0，禁止自动重试。真实控制owner自己的child通过wait4已知exit0、无遗留。

## 解释器部署

官方CPython3.13.18解释器17752字节，SHA256 5d782b88e6d48cc376d3e4b890539876ccaf7235acb1a265b7880ba471432cba。针对当前精确文件执行一次0777→0755，前后完整字节、inode/device/owner/nlink/size/mtime相同，父目录记录不变。原严格读取门通过；没有把早先失败run的缺失stat反向补写。

## 实测成本与尚待验证

真实whole controls child的wait4 CPU为0.171507秒，墙钟至终态观察0.530790495秒，RSS24772KiB。owner自身CPU前缀0.070580522秒、墙钟前缀0.571614220秒；entry自身CPU前缀0.005540208秒。嵌套墙钟不相加，setup/checkout/upload及货币成本未完整计量。

本结果不等于live152模型、外部generation lease、跨主机提交、独立多运营商训练、全程序安全或端到端加速已经通过。后续真实模型结果需要原始full logits、完整76恢复、单helper退出和seal.done后的持久接收，以及外层完整终态与费用。
