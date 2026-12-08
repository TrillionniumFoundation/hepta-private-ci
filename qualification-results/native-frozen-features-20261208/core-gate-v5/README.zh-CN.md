# Core v5 原始构建失败与 v6 修复边界

实际 v5 job `1a255ebfdf6-e37d-1c858`，源码
`f63fbb340b28a8c61337f27373fb20cf125f5821`，10,812 个冻结源文件。
命令为 scoped `just test`，两个测试线程、0 自动重试。原 RESULT
为 2,313 bytes，SHA256
`83824e5dfa4859afc4450eb672dbd1920fe1be0cf82497d336fcacd031047208`。

实际退出 101，构建阶段发生四个 E0308，0 测试执行；
命令计时 673.922915603 s，源码前后未变。原 TEST.stderr
为 134,183 bytes，SHA256
`103fa38c40a9bf696d3e1ffd47d8603f2c286567375c5811afa2e7eabdf66184`，
完整原件保留在 Desktop 的 v5 gate 目录。

四处均为新 Tool 测试夹具把 `std::io::Result` 传给只接受
`SemanticPredictionResult` 的 helper：两个 `write_new` 调用、
一个保存 helper、一个 chain `write_new`。修复 `fe353a5`
直接传播真实 IO 错误，保存 helper 明确返回 Ok；5 行新增、4 行删除，
没有修改生产时钟、生产授权、模型计算或测试断言。

v6 是新源码新任务，不覆盖 v5。v6 启动时仍为未完成，不能把这里的
修复审查当成测试通过。独立普通入口和 Tool opt-in 尚需实际运行；
尚未执行 just fix / just fmt，生产 deadline 和原失败记录保持。

原 v4 的 453 PASS / 1 TIMEOUT 同样保持失败。超时测试原本在单个
60 s harness 内执行三套完整独立 realm；后续 6fffced 仅将原三套
分别成为独立测试，保留全部拟合、撤回、签名和拒绝断言。不能说
三套合计仍只使用一个 60 s harness，也没有延长任一生产 TTL。
