# 原设计的执行前补充

本文件补充原 `NEXT_MEM_CLOSED_LOOP_ZH.md`（SHA `b042c9959f22d2e190e03a5be6298de54e2a297a6f4181e488dd8377f7b2253d`），不改该原件或其 19 项旧 pins。

1. 原设计当时尚未定位 MEM B3 build receipt。Root 现已找到 `cbae9bf26407225452148539dc1cacf6b4ceea1c` 下原 38,988 B evidence archive，SHA `ed670c13175c8075d1f585815532327f25840a733052b37a748aedd4776e6d38`。V2 只读审核核了 42 成员、41 hash、九源、原 input/output/object、当前库与 B3 image，以及原 130,795 B 恢复回执/254 compiler pins；没有重跑 B3/native。新的 provenance copies 与 SOURCE pins 分开。
2. 讨论中的 BOOTTIME 映射方案未实现或执行，已撤销。实现固定 Linux CLOCK_MONOTONIC；Rust 先取原 Instant，随后经过真实 Python clock IPC 取样并保守减去完整 elapsed。一个 episode 的 setup 和三阶段全部共用原截止，不在阶段间续期。
3. 最小功能例固定为三包、六个独立 episode。其公开 slot 激活、故障调用与 setup 都单独计费；40 f0/2 VM 只是首次资格成功时的预定核对数。旧 1,531 数值案例与旧 53/40 service 资格不重新执行。
4. 正向动作只来自真实 H12 buffer。预期 WRITE/HOLD/RESET 放在评价私有文件和合同中，控制器不读取这些断言；动作固定后才解析真事件评分。纯 host 拒绝测试和真实故障 episode 在协议中分别标明。

此补充没有产生新的实验数据、编译器资格或生产效果证明。
