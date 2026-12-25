# Kaggle 新私有 GPU 封套：生命周期独立静态审阅

审阅者：`/root/hia_runtime_audit`。本审阅仅完整读取所列源与固定工程协议，没有导入候选模块、运行夹具、调用 auth/provider、安装、访问 GPU 或执行模型。

## 结论

对本次提出的生命周期与收集合同，**未发现需阻止已获根批准的 35 项 CPU 工程资格的实质源码问题**。这不是 GPU 实例资格、正式 dispatch 授权、模型数值通过或 provider 资源实测。实际私有 Kaggle 执行仍需按根的独立审批与正式 owner/plan 合同。

本轮读取了 controller、child、contract、io、result、collection、两个 bootstrap 和 host entry 全文；复核 resource helper 的 PGID 采样、内存两分支和 child limits 衔接。输入 pins 保存于相邻 `HIA_LIFECYCLE_STATIC_REVIEW_PINS.json`，与 `REVIEW_INDEX.json` 所列字节核对；prepared framework/release 对应原稿的字节一致性也已静态核验。

## 已核实的关键顺序

1. 新 controller 先绑定明确事件、固定 `/kaggle/working` 输出根、原生私有输入 attestation、七文件完整字节清单与只读复制，再创建唯一新 session 的 Popen child。子进程入口 `-I -B`，在导入新框架前逐字核固定七源；不把 provider/account 凭据随意转发给科学 child。
2. 父进程的 CPU 10/11 s、AS 256 MiB、NOFILE 64 等限制在 Popen 之后降低。因此这组父限制不会被新 CUDA child 继承为无法提高的 11 s / 256 MiB hard cap。child 自身只降低继承限额，对继承的有限 AS 明确拒绝；没有提升现场限制。
3. child 必须自己是 pid=pgid=sid，父绑定 root start ticks。停止函数始终采样该 Popen 所建 PGID，leader 已退出也仍检查同 session 残留成员；未知 start identity 不授权 group signal。它不扩大到其他任务或共享 cgroup。残留进程需要清理时不会被正常成功路径掩盖。
4. 两条 pipe 非阻塞逐段读取、分别限 64 KiB，保留 prefix/seen/truncated/EOF 和 read calls。超界立刻进入失败与 owned cleanup；GPU/group CPU/RSS 采样的实际最大间隔被保存，不伪称每 100 ms 的硬实时保证。
5. 科学 source 必须正常返回，`SystemExit(0)` 不冒充正常返回。resource receipt、完整监督 receipt、原始/副本输入后核、输出 ZIP CRC/member pins、六调用 ledger、重复字门分别验收；provider 的 COMPLETE 或 wrapper return 本身都不是科学 PASS。
6. 正常收集要求精确九个本任务工件及原 wrapper manifest；bootstrap failure 文件一旦存在就拒绝。原正式 record 的 event/account/intent/digest、dataset ref、manifest、完整 outputs pins 与本任务输入 attestation 全链相等。客户端派生 qualification 另存，不改写正式历史记录。
7. 准备状态的 `science_status` 门和资源 CPU 列表两项长度/类型检查已经落实；draft 不可借本新 host entry 进入正式科学任务。旧 Colab、旧 UNKNOWN 身份不在新入口支持域。

## 必须持续保留的限制

- 根已接受的 32 GiB 是该新 profile 的实例可观测容量上界，不能写成 provider API RAM quota、独占内存或 child 专属硬 cgroup。有限 ancestor memory.max/current 与 Google VM MemTotal+swap0 是两种不同证据，实际分支必须保存。
- 6 GiB 是自有组 RSS 采样阈值，3 GiB 是 Torch allocator 约束；采样可漏瞬峰，RSS 相加可能重复共享页，GPU driver/context 不完全包含于 allocator。代码和收集合同保留这些边界。
- `stop_owned` 不声称防止任意科学代码另建 session 逃逸；本次固定源和正常 child 合同才是使用范围。采样/权限错误会让停止状态未确认并拒绝，不得改写为已停止。
- 父 CPU 与 child/group CPU 不构成一个 hard total。最终 parent post-fsync/postflush 验收失败会传播为 bootstrap failure，独立 collector 因 failure 文件拒绝；不能只读取早先 attempt 内的 true。
- 工程资格中的实例/GPU/正式收集回执是合成输入；35 项中只有一个真实 CPU pipe-overflow/owned cleanup 操作。该资格不提供实际 Kaggle/T4 资源或模型正确性证据。

## 交接

可按根已固定的工程 protocol `98bf26bf…325c9` 与 runner `c90b8e3b…753bc` 继续唯一工程资格；本 note 不替代根对完整精确协议的授权。任何新 provider 执行仍保持此前独立审批状态。本审阅没有提出放宽 source、预算、CUDA mask 或原生产守卫。
