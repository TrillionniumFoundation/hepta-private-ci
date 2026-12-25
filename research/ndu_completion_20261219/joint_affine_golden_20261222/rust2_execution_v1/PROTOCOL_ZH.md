# GoldenRust2 最小执行合同

本包仅源码。独立于 Native35、旧 worker40 和 CLI；旧6＋1＋33不作本次证据。唯一编译对象为原五crate workspace 中 hepta-digital-joint-native 的 src/main.rs bin-test。原 Cargo.toml 没有 ci-test，所以保留其 default test/default features，只用 --offline --locked -j 1，不改优化/debug/Rustflags。原历史Rust1.95与本次固定1.96完整compiler epoch分列。

原 archive 正常ref ebbe2d7bad4e0a87e448d50d7c50d296858d7353，159110 B / 945b02c564591df1baba49748247825b6dffc0f3d81735e28cd6f4d4841bfbc1；已纯JS全解码核gzip CRC/ISIZE、tar header与成员字节，没有候选执行。新目录先物化并全读原91文件/776975 B。唯一源码变动：备份原1837 B tests.rs，再create-only写9065 B冻结后继，得到91文件/784203 B。原三family测试全部原文保留，补丁1hunk +156/−0。编译期HEPTA_TASK_NATIVE_SOURCE_DIGEST绑定新完整树，旧marker另存。

24原锁archive共2210471 B：18已与v16两次2268文件记录全pin相等；6来自Root正常发布45689c252740bebc6e5fd2e4954d96b2ee36dcc5。只读固定路径，不查凭据/网络。bounded gzip/tar仅普通成员，拒链接/稀疏/重复/越界。各原文件不变，新CARGO_HOME以标准directory source替代crates-io，每包.cargo-checksum.json含原package checksum与全部文件SHA。原lock/依赖source/manifest不改。执行cwd祖先Cargo配置首末必须不存在，唯一owned配置完整首末核。标准接口依据：https://doc.rust-lang.org/cargo/reference/source-replacement.html#directory-sources

完整读取NumPy actual47243e67、H1a2af1ba093-d253-29b78的3559019 B RESULT及MANIFEST/model/golden，核14预测/700 finite、dt1.0负域0predict与source/model首末。不会新做NumPy、AD、训练或下载；旧完整RESULT只校验而不重复嵌入。

四个命令均经原Owner/worker_checks，保留完整流、receipt字节、wait/ECHILD/group absence/双EOF：
1. 原crate Cargo no-run，正确manifest/src/kind=bin/profile.test与唯一executable。
2. 完整--list恰3名（旧三family＋新两例），旧一例不运行。
3. exact tests::trained_fit11_affine_numpy_golden_covers_fourteen_public_states。
4. exact tests::affine_golden_rejects_empty_duplicate_wrong_family_and_changed_history。

两run各须1passed、0failed/ignored/measured、2filtered、完整名称。第一例原validator拒dt1.0，合法dt.75域14次原Rust predict比较700值，strict abs<5e-12。第二例六个原数据变异拒绝。模型/容差不改；不是NDU/eta5训练、语义编码或全模态生产验证。

97路径完整compiler profile先保存再与76838ac4…比对；全部43命名输入（35外源＋7源含freeze＋AUTH）首末full pin/metadata同，workspace/vendor/配置全读，实际执行binary全SHA/metadata复核。PREPARATION保存全部准备尝试；其写入失败时RESULT仍保留准备费用计数、archive尝试及最后write。首错/partial/新文件保留，无回滚或自动重试。外部OOM/SIGKILL可能阻止RESULT，Root须保存H和原流，不补造成功。

600/540/580秒、8GiB/CPU200；compile420s、list10s、test各30s受统一剩余deadline。编译每流16MiB、其他1MiB；新写output独立2GiB逻辑字节采样帽，不冒全机/瞬时峰值证明。Python读8GiB/200000calls、write_new1GiB、受控证据JSON累计8MiB；不把Cargo/Rust全部OS I/O算作已测或0。原测试源码的869460 B数据读取计划单列。完整帽见BUDGET。

OUTPUT_MANIFEST覆盖顶层所有证据/流；workspace/vendor完整表在PREPARATION，target仅实际binary全hash，其余generated文件保留并计量。Root全字节物化7源并正常发布后，AUTH只填approved=true与真实source_publication，再固定完整AUTH SHA派一次REQUEST。旧H不重放，当前新actual=null。早期CORE_INDEX的entry增加失败费用摘要及四命令JSON预留（3hunks +10/−1）；精确差分另附，最终全部以DELIVERY_INDEX为准。
