# HCU1 动作提议对接

## 用法与边界

`compiled_use.propose(actions, generation, capability_digest, allowed)` 接收已经给定的代次、32 字节非零摘要、宿主提供的当前动作掩码以及 1 至 64 个有序元组，生成不可变 `Proposal`。`verify(proposal, generation, capability_digest, allowed)` 重新检查当前绑定和每一个字节，返回动作元组。两者只处理数据，输出固定为 DENY_ALL。

|元组|掩码位|附加约束|
|---|---:|---|
|`('ReadAccessibilityTree',)`|1|空载荷|
|`('Click', target_digest, x, y)`|2|来源应是先前可访问性树里已观察到的元素，摘要非零，坐标为 i32|
|`('TypeText', text)`|4|UTF-8 长度 1 至 160 字节|
|`('Scroll', delta)`|8|i32|
|`('CaptureRegion', x, y, width, height)`|16|坐标为 i32，正宽高乘积最多 16,777,216|

模型可给出候选文本或动作。动作摘要不能证明目标元素的实际来源、宿主授权或物理结果。真实电脑或手机执行还要通过独立宿主验证、最终使用授权、真实效果端口和结果核验。此代码没有浏览器、ADB、设备输入、执行队列或运行中的用户应用接线。

## 实测与复现

在连接的 Linux 开发机临时目录离线构建，任务 `1a2c644b993-49c7-1ff60` 退出 0。双实现均使用仓库单元测试的模拟 grant。原始标准输出完整 2,215 字节，保存在 `PROPOSAL_RUST_CHECK.json`。本次构建保留了 [原始 Rust 编解码与测试](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-compiled-use/src) 和 hepta-types 的 bounded、identity、digest 模块。离线最小 Cargo 清单只导入所需的这三个类型模块和 sha2 0.10.9，未编译完整产品工作区。

原有 11 个单元测试通过。独立 Rust 程序与 Python 适配器对五个操作码生成六帧，包含中文、最大长度文本、整型和面积边界。1,536 字节及整个提议摘要完全一致。每次单独翻转一帧一个字节的最低位，对所有字节分别测试，两个实现各拒绝 1,536 项。Python 另拒绝 36 个越界、过期、掩码变化等输入。未穷举所有位或所有字节组合。

使用 Python 3.10 及以上、Rust 1.95、已缓存的 sha2 0.10.9 及其依赖，在当前目录执行 `python check_proposals.py REPO/codex-rs`。源码摘要有差异时拒绝运行。完整输出中单元测试用时可能不同。
