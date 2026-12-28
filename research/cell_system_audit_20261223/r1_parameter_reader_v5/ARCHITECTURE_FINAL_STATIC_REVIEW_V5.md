# R1 V5 最终格式差异独立静态复核

结论：GO_STATIC_WITH_LIMITS。未发现需要阻止发布的语义变化。此次为文件与差异审阅，0 Rust 编译、0 测试、0 原生调用；不把静态复核重新计为资格执行。

## 固定输入

- 父提交 47067a56e3dfdb2196e694e8fbbd7bf5037cd43c，tree 28b7518eb3ec831c2b2d9cb7ae911b86afe28d76。
- FINAL_SOURCE_MANIFEST.json：24,932 B，SHA256 8dea09c0c3f095f36fbaa32d7a01773e385a19cc3e0324952de1f1a7403197dd。
- FINAL_VS_TESTED.diff：106,069 B，SHA256 8a5fe9ee35878aed2d4bbf15e6fd98d3c15e6fc0bd3a0c95b095ae2fea114b05；已阅读全部 2,322 行。
- 原源包：106,747 B，SHA256 f10a6f728463f8cf16f0f5292c45eb959aa609ca83b97b9c18e117615c3f2a47。向 ROG 的只读源传输及 create-only 解包逐项验证全部 17 个 final 文件的 bytes/SHA256/Git blob；原 Pocket 文件未改。
- ROG artifact-only 取证 job 1a2a4ba363d-d253-15de8，权威 exit 0。取证记录 /home/qian-qi/hepta-cell-fcf2-cj04-sequence-20261223-v1/R1_FINAL_RESTORATION_V1.json。

## 审阅结果

1. cell_parameter_closure 与 AgentdCellParameterReader 的变动为排版、逗号与闭包大括号。完整三 payload 读取前的预算/manifest/receipt 检查、I/O 后 CURRENT 与时钟复核、失败后永久 Invalidated、DENY_ALL 权限返回均保留。
2. sequence_parameter_reader_v1 的实际 head 解码、完整 layout/兼容元组比较、CURRENT 复核及进入原 stage 的调用顺序未变。agentd_sequence_cell_v1 的新参数分支没有在此次格式中改变：原 pending/readback、Ready 前检查、receipt 后评分门仍按已审原逻辑。
3. lib.rs 的 module/use 排序，worker BUILD.bazel 的列表换行，无导出删除或新增未审入口；原测试 source/include 路径保留。
4. 两阶段签发 fixture、真实 head 数字断言、先 capture 再 expect、冷恢复/pending、预算失败的 FD 游标和永久失效断言均保留。共享 fixture 的变化只有换行；没有把断言删去、缩窄错误匹配或改变期限。

## 资格边界

原 owner 5/5、最终 integration 5/5、owner+worker 386/386、Agentd lib 310/310 的实际记录由原执行方封存；本审阅不新增这些执行。原 V3 1/5、V4 4/5 失败与其修复史必须保留。最终源码经过 fix/fmt 后没有重新运行测试。R1 没有安装或消费 CLI，不能把旧 797 CLI 身份称为这次新 R1 CLI 资格。数值、签发、source 和 scorer 的 fixture 边界不变，未证明默认部署、上游 encoder/adapter forward、学习收益或 RSI。
