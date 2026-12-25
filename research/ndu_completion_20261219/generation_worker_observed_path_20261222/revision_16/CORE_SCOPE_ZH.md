# v16 核心：8 GiB 有限后继

父索引 de814a774cc7c1d5dfa3a07e5ee31cdbdfd0e585；实际 v15 负结果固定于 0dd5f6a946e04bcb8c2742ed9db13a82039739cb。没有执行新 H、Cargo、测试或宿主/ref 写入。

六个 Python 的精确父差分共 15 hunks、+134/−14。新 retained_v15_oom 读取原十文件并比较完整 pin/metadata，原三个未产物保持缺省；首末各一次，仅保存小于 16384 B 的明确事实和完整身份，不嵌入 3.37 MB 原日志。v14 及更早原函数不改。v15 六个 profile PASS 计为历史，不给新轮信用；partial worker compile 没有 build-finished/receipt，success 与进程组不存在仍未知。

唯一资源数值变更是新 H memory_max_bytes 从 4294967296 到 8589934592。冻结表、AUTH 和主入口将相互核同此显式合同；它不是当前 cgroup 实测或足够内存的证明。两条实际 Cargo argv 均保持 -j1；ci-test、default features、目标、过滤与 40 项/10 命令逐字保持，worker_checks.py 完整复用。

仍用 v6 原 checkout/cache/target；完整 10461 文件、110392201 B 已安装树必须由当前 tree_identities 通过。MODULES、6810 B observed 宏和 18646 B fixture 仅读；零新树写、零修复重放、零依赖复制、零 GET。新源/输出分别为 -v16/source_v1 与 -v16/validation_run_v1。

完整磁盘域 17→18，仅新增保留 v15 根；活动域仍是 warm_v6 与新 v16。原 20 GiB aggregate、12 GiB active/minimum free、600 扫描、时间 1800/1680/1760、共享 Cargo 1500、CPU200、8 GiB 读、1 GiB 写及 8 MiB metadata 帽不变。当前只读进程观测增加精确 v15 unit/root，仍保留权限未知和非原子观测边界，不声称全机无 writer。

固定源成员数保持 63 payload + freeze；外部原件 84→94。bootstrap 65 次/4 MiB 不变；source_identities 148→158。v15 十件 3370871 B 通过两次 source-identity 和两次 retained helper 共额外 13483484 B、40 次完整文件读取、76 次正常 read_block（含 EOF）；全部仍计原总帽，短读/失败不免责。不新增全树扫描。最终源/authority 字节数以总 freeze/map 为准。

原 owned_command、worker_checks、warm_state、compile_resources、compiler_epoch 复用；本批不是最终可派包。完整 source freeze/map/REQUESTS 与 Root 实际 AUTH 尚待最终同批绑定。原 Native provider、encoder8、thin4 均不纳入本轮原40。
