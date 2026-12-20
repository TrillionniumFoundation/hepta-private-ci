# Rational32 全 NDU 工程实际结果

## 已完成

唯一正常 GitHub Actions [run 50561642895](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50561642895)，job 156013341548 已 completed/success。产品测试源码固定为 `230a08cd239560cfb8340f0e3c2912bb8752e0aa`，工程事件为 `ad814ad712698feffc099425c1bbc8e79be32475`；ROOT 在发布前另经正常 jobs 接口读到同一 job 和全部步骤成功。

原 JUnit 与 nextest 全日志分别给出 204 个一致且唯一的 testcase：198 个库测试与 6 个二进制测试，0 failure/error/skip。65 个指定叶各出现一次，旧55个保留并新增10个 Rational32 叶。旧工程的194项结果没有被继承为本轮新源码的测试证据。

[独立审阅](REVIEW.md)和[完整数据核报告](REPORT.json)共26,842项保存数据检查通过。80个源码针与5阶段快照、完整scoped Git树和650条manifest均绑定原件。整份 [Rational32_Whole_NDU_50561642895_Originals.zip](Rational32_Whole_NDU_50561642895_Originals.zip) 为2,379,069B、SHA256 `3b4ac5e386e195376260da06eed63098d07670c9c64def4a8a3f3340c0ad5ccf`，含657个原件、解包总计9,341,222B；全部成员CRC及字节身份已核验。正常Git创建返回预期对象25c87fef，但工具不支持整份二进制回读，该限制保留。

## 格式后像与源码应用

实际顺序为一次 `just test --locked -p codex-hepta-ndu`、一次 `just fix -p codex-hepta-ndu`、一次 `just fmt --base b6178b6a7310b0b705a25d91adfe8a95ff7c997c`；三个命令均正常退出0。test与fix不改80个源码针；fmt仅修改两个 Rational32 文件。完整15,817B差分已经独立正向/反向逐字复原，ROOT另全文检查15个hunk，并确认当前研究分支仍是相同前像：

| 文件 | 实际测试前像 | 本次应用的格式后像 |
|---|---|---|
| rational32_monotone_step_shadow.rs | 3710af4a00da94ec6e82fb9f435cf82a7f3f44fc | 7d0fd8b1f9897d6196308f96602d0fb0754d8ff0 |
| rational32_monotone_step_shadow_tests.rs | a4bb1d4f36a354197a411caf0ece7c8022fd5c4e | 74d2c46473aebd96046bab5fcd437a263beefe34 |

变化为标准formatter的换行、缩进、简单闭包块和宏参数排版。核心计算、测试断言、身份域以及原权限字段均保留。以本次树条目应用实际formatter后像，不重跑已经成功的科学或工程工作；`postprocessed_content_tested=false` 作为原事实保留。

## 对 NDU 主线的意义

原32条质量承诺按各自整数分母及原物理Q16概率精确结算，避免将有理等号先舍回Q32造成误拒。此接口与原单调NDU局部步的效用、原continuation、公共可见信息、零倾斜后继义务一同验证。204项通过使新接口获得整个NDU crate范围的实际回归证据；完整全局Bellman求解器、共享神经权重策略、真实encoder训练、留出泛化和生产采用仍分别需要后续结果。

## 原件、资源与边界

test/fix/fmt分别报告47.992535591、19.520832062、0.214904547秒；receipt记录publication前wall71.376921675秒、self加已回收child CPU67.613211秒。RSS观察分别保留，未相加为强制总组内存限制。实际完整日志50命令及停止记录已核验。

[可发布索引](DELIVERY.json)列出32个独立文本原件及完整ZIP。临时下载响应含签名URL，原响应只在本地留存，未挂入本次Git树。原reader的nextest数字补空格误读及其修正、初始本地目录不存在和二进制读接口拒绝均在原报告中保留；这些事件没有通过重跑产品测试来覆盖。

ROOT 发布评审仅依赖此次正常运行及固定源数据；本次没有改写历史测试数字，也没有把局部shadow接口表述成全模态模型训练已完成。
