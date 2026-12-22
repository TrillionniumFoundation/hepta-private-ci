# V2：失败前缀的双端算术计数修正

V1 原件保持不变。独立静审指出 `Interval::add`、`subtract_point` 和 `square` 在首端求值失败之前就把双端计数增加 2；首端的 `down(...)?` 可能先拒绝，使未执行的第二端也进入失败计数。

V2 唯一 Rust 源变化是将这些计数分别移动到每端实际求值前各增加 1。下端仍先计算并检查，上端仍随后；所有正常结果位、原始输入、阈值、profile、成功总计数和资源合同不变。程序未编译或运行，此处不是执行失败或实测通过。

`V1_TO_V2.patch` 是仅对 Rust 原件的完整差分。checker、THEORY、PROTOCOL 和 EXECUTION_PLAN 原字不改。新的源码 SHA 与本候选 `FREEZE.json` 绑定；后续 launcher 必须只绑定 V2。
