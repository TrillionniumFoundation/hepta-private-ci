# revision 02：编译 flags 来源补齐
原 v1 八件及实际 source-only 记录保留。
捕获域增加 RUSTFLAGS、CARGO_ENCODED_RUSTFLAGS、CARGO_BUILD_RUSTFLAGS、CARGO_TARGET_*_RUSTFLAGS。
前两项依据已发表 v6 helper 的显式空值，先保留原继承私有值，再验证实际 base_overrides；不是新增静默清理。
配置 [build]/[target] rustflags 与 [env] 对所有上述键的注入均记录并拒绝；不实现新的 Cargo 合并解释器。
原目录、feature/manifest、6/8GiB及原RAM/CPU/截止预算均不改。
本稿仍无 capture/metadata/build/Native 执行；新控制器接线另行冻结。
