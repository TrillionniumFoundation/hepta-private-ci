# V4 AuthBus 正常 FIX/FMT 作用域

本合同仅属于新的 AuthBus V4，不改变 V3 agentd scope 或 V1/V2 终态。四控制源仅 effects 的硬 prefix 与说明两个字串从 agentd 改 authbus，其他行为保持已审 V3 原字。

1. 修改/TEST 前读取固定 main554 的 codex-rs/hepta-authbus/ 完整 tracked regular .rs catalog。catalog 的全原 stdout、path/mode/blob/size 已保存。STAGED、BEFORE_TEST、AFTER_TEST、BEFORE_FIX 只允许原六精确目标；两个新增路径须严格 Git 树/文件系统双 absence 和 create-only。
2. 进入 FIX 后，且仅 AFTER_FIX 或该阶段 FAILURE_AFTER，才允许发现 catalog 内额外既有 tracked Rust。它们只能是 unstaged M；不接受跨包、删除、rename、额外创建、mode 或逻辑 index 改动。FIX 不会获得任意 prefix 权限。
3. 每个 BEFORE 的 source_state 必须等于上一已接受 AFTER。TEST 后像仍须等于其输入。FIX 后逐项对照实际 BEFORE，变更只能在 AuthBus .rs 内。FMT 仅限 BEFORE_FMT 的真实 dirty 路径，不扩大到 crate 全体；原 formatter skip_children 与 build inputs 保持。
4. 额外文件的 before 是在 FIX 后按固定 commit/OID 读出的完整 Git blob，明确不是 FIX 前的物理文件观测。单次 cat-file --batch 输出逐 header/长度/OID/SHA 校验并保存完整二进制容器、offset 和成功前缀；末尾须恰好 EOF。实际 after 是每阶段 exact_read 的完整文件字节和九字段身份。
5. stdin 先完整 create-only 保存/fsync/close/全读核验，再以 O_RDONLY|O_NOFOLLOW 的常规文件 fd 从 offset0 给 Popen；不是先同步写 PIPE。父 fd 单次 close，spawn/close/readback 原 first 与 cleanup 保留。原 select/drain/group kill/reap 不变。不声称独立观测了 child 实际读取字节数；完整协议回复只是逐项对应的证据。
6. 只允许全生命周期一次 baseline batch；若它失败不重试，若后续再出现未包含的额外路径则明确拒绝。Evidence.failed 或阶段失败都阻断下一个正常副作用。FAILURE_AFTER 仅保原允许读取，不重做工具或补写原文件。
7. 原 caps 全保留：128命令、32MiB双流、64MiB证据、2MiB final reserve、2400s工作、8GiB per-process AS、16GiB盘门。细界为 catalog4096、extra128、single1MiB、每轮extra8MiB、stdin64KiB；触及任一界会保前缀并失败。
8. 六目标与27 build guards 不增加 Controller.command，继承正常<=80/含一次失败收尾<=87 的保守界。两项各5s cleanup 不合并宣称5s。正常 nextest retries=1 未改。
9. 最终 TEST_FIX_FMT_COMMANDS_COMPLETED 只表示三个正常命令和各自守卫完成。只有 tested_source_state 得到本次 TEST 资格；后处理后的实际源另存，不追授测试通过。V4 原件完整获取是接纳必要条件。
