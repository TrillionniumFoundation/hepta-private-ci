# 同一冻结源码的默认门与显式 CLI 覆盖

Core v6 实际源码 `fe353a55cf4aa99c64654444a5f34042e1c1f996`，
10,812 个编译输入；job `1a255f956f9-e37d-1c8f0`。
实际 scoped just test 退出0，645/645通过、27 skipped，测试区间
562.672 s，命令区间646.648890208 s，源前后完全相同，0自动重试。

原 RESULT 仍为FAILED且逐字保留：检查脚本正确发现两个必需的CLI
解码测试未执行。该binary的Cargo target原本test=false，故默认
package测试只编译生产binary而未执行其单测。

同一源码下新job `1a2560834a2-e37d-1c9a7` 显式选择
`just test -p codex-hepta-agentd --bin hepta-learning-research`，
两项解码测试实际2/2通过、0 skipped，原命令14.883621196 s，
测试区间0.025 s，source unchanged。原件见同级cli-parser-v1。
这是追加覆盖证据，不将原645写成647，也不改写原检查脚本FAILED。

Cargo官方target规范明确按名字选择的target忽略test=false：
https://doc.rust-lang.org/cargo/commands/cargo-test.html#target-selection

旧v4超时、v5四处编译错误、第一次真实正常入口解析失败全部保留。
上述工程门不证明后续普通入口或Tool显式生命周期成功，也不证明
更新收益、采用、独立科学样本或RSI。未执行本阶段的just fix/fmt，
之后的显式工程测试仍属于当前测试阶段。
