# runtime executable 构建准备的窄回归范围

状态：NOT_RUN；没有执行测试或生成攻击输入。目标是保持原测试语义并补齐正常构建依赖。

1. 正常双 package fixture：consumer 的 integration 测试真实调用另一个 package 的小型 binary；干净临时 target 里准备步骤构建 binary，原 nextest selection 不扩大，正常测试成功。
2. 同一 fixture 的普通业务失败仍返回非零；build 自身失败须原样失败，不能把缺 artifact 当成没有测试可跑。
3. 仅有 unrelated package、不同显式 --manifest-path workspace 或单 library 的现有 fixtures 不被偷偷带入本仓 CLI。
4. 对声明 package，scoped metadata 与 forced full metadata 都经过同一构建前置；保持 GraphFreeFilter 和原 argv，不用 metadata 开关伪装修复 executable。
5. 自定义 target-dir/合法 build profile 下，消费确切 build artifact；已有显式路径若不存在仍应失败，不放宽 cargo-bin 或 DriverHost 的检查。
6. 真实 Agentd native integration gate 由 ROOT 构建同源 CLI 后继续原 just test，原失败日志和新完整结果分开保存。

现有脚本测试通过与否、CLI 是否能在当前 host 构建、原 crate 最终测试结果均需要实际回执，不能由本静态审阅预填。所有动态资源与进程操作留给 ROOT。
