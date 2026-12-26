# 宿主 authority clock：原生资格结果

**9/9 新增时钟测试通过。** 原进程 `1a24b4c3da4-e37d-13d54` 已确认 succeeded / exit 0，完整输出已持久化。测试、自动修复和格式化三阶段均成功，原共享锁已释放。这里验证的是可信宿主条件下的时间投影、持久下界和拒绝行为，不是远程时间认证，也不是训练收益实验。

## 实现与信任边界

`HostAnchoredAuthorityClockV1::from_host` 使用真实 `SystemTime` 和 `Instant` 采样，加载独立 durable CAS<u64> floor，然后才建立可返回的时间。每次调用在同一 mutex 下取样并进行 CAS，相同毫秒也校验底层 store；不确定结果、回退、溢出、年龄超限或 skew 超限会永久 fence 原实例。

持久操作完成后再次检查本次 elapsed 差、当前 wall 对当前 projection 的差、当前 wall 对真正返回值的差。这样避免慢 CAS 的旧时间被返回，也避免 wall 回拨恰好掩盖这次延迟。静态复核中指出的精确反例与三个拒绝条件记录在独立 review；测试包含普通延迟、wall 抵消延迟以及当前 projection 已漂移三种情形。

该组合明确依赖可信 operator/OS、单调时钟速率、专用单 writer 和外部 frontier custody。它不会证明 UTC 初值或防御同时回滚两个存储的管理员，也不会制造 lease、签名、来源许可、ModelUpdate 或 FinalUse。最终取样点的时效检查不能替代调用者在真正使用时重新检查。

## 实际覆盖

九项测试分别验证：真实 host monotonic 时间与 restart floor；过期 anchor 的永久拒绝；双向 wall jump；elapsed 回退和缺失/错误样本；CAS 已提交却返回错误时不再重试；三种迟到确认反例；相同毫秒仍检查 expected 冲突；整数溢出与未来 floor；真实 host 时钟与原 FileFrontier 的关闭/重新打开。

其中错误/延迟样本与不确定 CAS 由明确的私有单元测试输入构造，不宣称真实发生了掉电或文件系统故障。实际系统时钟和文件 reopen 测试使用真实 API。nextest 选中 9 项，**184 项 lib 测试未选择**；没有重复执行此前的 185 项 package 资格测试，也没有把本轮结论外推给未运行测试。

## 精确源码与后处理

| 文件 | 测试时 SHA256 | 最终 SHA256 |
| --- | --- | --- |
| authority_clock_host.rs | `61c74f7e011dcc2211dd08a6dfca1f498ee943781f0f48b1efb4b30242d9c7bf` | 相同 |
| authority_clock_host_tests.rs | `46f78a9948ab81d1881a0a7e02a09b8e236493397cdb0c0fe48506b7d5bf7075` | `3a741fe3f93f9190996d84ef017c37e2c9497339f977a31ef2ee5428947c86cd` |
| lib.rs | `5ada70ec134642c8d70ef62d5f36af1257e27aee83088f7c12e32afaf412b68d` | `5f171a8fd448fee9cc7fc2616b9d8d4bcbb66fbcfed0591250338dea5488b637` |

生产实现没有发生测试后变化。自动修复只把最后一次测试调用的 `reopened.clone()` 改为移动已有 Arc；格式化只调整该测试换行和 lib 的 module/export 顺序。这些精确差异已阅读，并且测试时源码、每阶段源码和最终源码都保存。没有为纯格式及末次测试 Arc 清理重复跑测试，也没有声称最终测试文件与测试时字节完全相同。

此前已验证的 `authority_frontier_file.rs` / `_tests.rs` 分别保持 SHA256 `952f5442f2b3ec7240802420828908b508d74b3a0992d7b2d9794ff5b19a29d0` / `e81e03e60a62e8ffe2cfc8ad01aa22f606b712856597bf47ea17d710a3bfbee5`，没有改变。lib 的公共集成是保留 frontier 导出并增加本目录 `LIB_EXPORTS.rs.txt` 中的 clock 项；若当前分支还有别的并行变化，应合并这些项。

本轮复用正式移交的独立 native source 副本，原产品基线 `9c0dd24a40723fb1b4529530eb35d4c2bf11928f`，诚实本地 projection commit `81ef576e81f1287cf8bb6dc7599f2b53f3e6ba5c`。11434 文件基线和前序 frontier SHA 在安装前核对；每阶段检测范围外变化，结果为空。

## 成本与容量

| 阶段 | Wall 秒 | Child CPU user 秒 | Child CPU system 秒 |
| --- | ---: | ---: | ---: |
| 9 tests，含编译 | 14.798585 | 15.009885 | 1.413160 |
| just fix | 31.277193 | 28.960580 | 1.758191 |
| just fmt | 0.336668 | 0.213871 | 0.136905 |

整个 runner 为 54.262771 秒；nextest 内测试总调度时间 0.090 秒，真实文件 floor reopen 项 0.087 秒。上述数字是本次资格执行成本，不是吞吐基准或部署延迟保证。

**现有 FileFrontier 只有 16 MiB 上限，并在每次 load/CAS 重读验证全历史。** 每个不同 projected 毫秒值新增一帧，帧占 `4 + serialized_record_bytes + 32` 字节；同毫秒 no-op 不追加，仍检查历史。历史增长既消耗容量，也增加每次调用成本。必须按实际 distinct-ms 提交数、帧大小和调用率预算，不能声称该有限日志已支持连续 20 小时的高频 daemon。达到容量或失去新鲜度后拒绝；本轮没有重置、截断、丢弃 floor 或临时压缩。更长运行期的受保护 checkpoint/恢复协议是独立工作。

## 完整证据

`native_clock_attempt_01.tar.gz` 包含 **41 个原始文件**：完整六份 stdout/stderr、receipt、测试前与各后续阶段源码、最终源码、精确差异、冻结 staging/manifest 与实际 runner。压缩大小 69957 bytes，SHA256 `94e856fdc9ecdbae2594bc3a71c1520ac83a5e7895c5b0dd27142fb5c2e42cd7`。已在另一执行环境解包并逐个验证 41 个成员大小和 SHA256，全部一致。HOST_JOB_START/STATUS 另附原工具返回的进程身份和终态；没有只截取成功摘要来替代完整记录。
