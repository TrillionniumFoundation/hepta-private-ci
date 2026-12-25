# Worker v4 控制路径窄差分独立审阅

## 结论与范围

在本次完整读取的固定源码范围内，未发现新的确定阻断。v4 把已发表的正例目录修复接入实际 built 父树，并增加 v3 失败原件、第五个磁盘根及第三个历史 unit 的绑定。原生产 owner、缓存复制算法、八命令检查器及 finish 未因本修订放宽。

这是 SOURCE_ONLY 审阅。审阅者没有执行 H、Cargo、rustc、Python、AST、测试、模型或宿主写入，也没有创建 tree/commit/ref。本报告不表示新 17 项已运行，不表示旧 5 个 native 通过可计入新结果，不证明磁盘峰值或时限必然足够。

输入总索引为 `de5ff50f72b76572b84c2c4ae9e0e306b1bba00e`，13739 B / `c4f93f81fed010929813e599cf367a611b0a52f2a3b6169a12adfc77e66f1796`。SOURCE_MANIFEST 为 `ebf9a7d099899d4689e9cb14012c0a892e464c29`，11799 B / `17e0c0457f42d828f0ed737b34f46acee8e0d6915f82e75728377ba0e8a4e9bd`。拟物化根为 `/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v4/source_v1`。

本轮读取 49 个逻辑记录、48 个不同 immutable blob，去重全文 371946 B；48 件末次完整 fetch 均与首次全文、长度及 SHA256 相同。完整清单另存 READ_IDENTITIES.json。新增控制/入口/元数据、11 个精确补丁、必要父文件和旧 built owner_tests 属于本轮范围；34 件复用项由父 SOURCE_FREEZE 与新清单逐项比对，不冒称重新语义审阅原完整仓库。

## 1. 精确修订及来源闭包

以固定父 ref `665712e71710672aac8ff4e27512fb9878ea6a76` 的相关文件和原始 blob 为父，11 个修订文件的 27 hunks / +260 / −89 均按完整文本正向及反向重构相同。此总数包含协议、AUTH、来源和 overlay 元数据，不是生产逻辑改动量。

其中四个控制核 worker_build / worker_disk / worker_inputs / worker_proc_observation 合计 13 hunks / +67 / −13；byte_inputs 与 run_stage 各只改新 SOURCE 路径一行。worker_build 的完整 finish 函数与 v3 父逐字相同。新 worker_checks 完整正文与父 freeze pin 相同；owned_command、worker_cache_reuse 亦与此前已读原件同字节。

父、新 freeze 都是 45 payload；逐项得到 34 同字节和 11 显式修订。新 freeze 自身 10408 B / `6c3bbd56b87bb4c709ef3563796ffb6fb899b30dfa4fa50f33bea1a6e42e4f34`；map 共 46 文件 / 1616956 B，relative、destination、blob、bytes/SHA 与 index 和 MF 全部对应。external_files 从 20 项增到 24 项，仅增加 v3 freeze / RESULT / MF / receipt 身份。没有用最新分支替换固定 built 父树。

bootstrap 成功路径读取 freeze、45 payload 和一个原 helper，共 47 次、1624679 B，低于原 64 次 / 4 MiB。预载源码全 pin 后才按固定顺序加载；run_stage 仍只有 build 模式。原 Python SHA 在 source boundary 中验证，AUTH 仍由 Root 在新的 transport 路径填写并以整文件 SHA 绑定，模板实际字段保持 null。

## 2. 正例目录修复确实进入实际 overlay

完整读取已发表 `101d10a568823fd34f3cff3fba8caf175883d632` 的 owner_tests 11994 B / `f2c55404f1183f9d588a5d347d00d104224343420f13f065c2d68db7436e5b09`，以及修复前 11894 B 文件和 built 父 9738 B 文件。

+5/−1 只将正例从不存在的 parent.path().join("valid") 改为已由 tempdir 创建的目录，并显式设 mode 0700。PermissionsExt 原已导入；valid scalarization、authority/context 和两个原断言未变。负例仍检查无效配置在 store 创建前拒绝。

本轮分别重构了两条链：修复前全文 + OWNER_POSITIVE_FIX 得最终全文；built 父全文 + PROFILE_OVERLAY 中完整 owner_tests patch 也得同一最终全文，并可反向还原。故不是仅给出小修复但实际 checkout 仍用旧测试。其他四个 profile overlay 行保持原字节。checkout 仍 10454 文件，目标总字节仅增加 100 到 110242454，caller 的完整树门同步。

## 3. 历史失败没有被升级

retained_v3_failure 在源、AUTH 和独立语义读取中绑定 RESULT 3964518 B / `33fd97d51f869cb8e17cee2821135d2ef074c6fb4aeb85aa621b1bac714b5e02`、MF 939 B 及原单条 receipt。要求 source_before/after 相同、admission/copy 完成、profile incomplete、后续四阶段 not_run、first_error=actual_expected_exit、framework completed cases=0，且单条原命令实际 exit 101。

v3 command 的 ECHILD、process_group_absent 和双 EOF 为 true；这与 v1 的 historical false 分列，不把后一次已关闭任务的事实转移到旧任务。v2 的原 PermissionError、零命令和未完成 cwd 观察仍原样消费。主入口前后都再次读取上述固定原件，失败进入本次首错/cleanup，不能继续假成功。

本轮完整读取 Root 已发表的 4049 B v3 review（blob `72d7b3fd8fb12b3b4b26db65283c3b7c962c0d21`）以核对固定原件 pins、0 framework / native 5 pass 1 fail 与目录错误边界；没有再次重组 3.96 MB RESULT 八分片。因此本报告的实际历史事实来自该已明确署名的原始核收说明与固定源码门，不声称审阅者独立重新核收全部 v3 实际输出。

新增 v3 三原件语义读取每遍 3970266 B；四项外部 identity 每遍 3979799 B，两类首末共增加 15900130 B，仍计入原 8 GiB 读取帽，不隐藏为免费历史引用。

## 4. 五根磁盘与当前进程观察

WorkerDisk 将 original execution_assets_v1、retained v1/v2/v3 和 new_v4 五根相加。旧 assets 2 GiB、新根 6 GiB、总 8 GiB、开始至少 8 GiB free、copy 前 520 MiB 预留均不变。三 retained 根每次 strict 扫描并与第一次完整 metadata 摘要相等；新增 v3 不漏计其旧 target/checkout/cache。源 LICENSE 和 nucleo LICENSE 的两项精确链接合同不变。

这是按路径字节与周期采样的计量，不是原子配额；源码也未宣称 8 GiB 一定够。新根中间允许已明示的消失项，retained 根与最终严格门不因此放宽。扫描异常、超帽、metadata 漂移仍保存首错并拒绝。

proc 的算法正文与 v3 相同，只加入第三个精确 unit 和保留根。copy 前、Cargo 前各一次，均受 10 秒局部和 540 秒全局 deadline、4096 PID / 8192 entries / cgroup 16384 B / cwd 8192 B / unknown 64 的原帽约束。精确 unit 活动或可读 cwd 命中旧根即拒绝。仅同 UID 的 cwd PermissionError 显式记 unknown，coverage=false；其他格式、身份、IO 错误仍拒绝，已消失 PID 单列。没有读取 env/cmdline、提权或 kill。

因此观察结果只说明本次可见范围；不证明无持 FD 写入者，不将 unknown 当 absence，也不证明旧历史 group 已关闭。可靠使用仍须通过固定内容复制和首末身份门。旧 proc6、finish5、copy3 不在本次重跑，原有限回归不升级为新实时环境已验证。

## 5. 八命令、十七项与首错收尾

固定选择器是 6 profile + 4 borrow + 4 worker integration + 3 worker lib memory，共 17；memory 三方法中的 6 内部迭代不另加测试数。原 worker_checks 对实际 Cargo JSON artifact 核对 crate manifest、src_path、kind、profile.test、独立 lib-test executable 和两 rlib；不能用 integration binary 代替 lib-test 或以过滤零例通过。

八条命令都沿原 owner；非零借用只接受指定 E0502/E0515/E0594 与固定源位置，其余命令要求真实整数 exit 0、双 EOF、ECHILD、group_absent、完整原流和一致 receipt。正常 counts 只由本次检查器 observation 得到；部分执行、首错、owner_exception、validation_error 和 not_run 仍保留。

540 秒工作、580 秒最终及 stdout 后门、600 秒 H、4 GiB / CPU200 不变；两 Cargo 共用至多 450 秒窗口，四 borrow 各 10 秒、runtime/memory 各 30 秒还受绝对剩余时间约束。8 GiB / 200000 次显式读、1 GiB Python 写、8 MiB 累计 JSON、256 文件 / 1 GiB 输出帽均保留。新增失败摘要与旧原件读取被明确计费，未发现由这次已知固定增量必然导致帽溢出的证据；这也不是未来 Cargo 输出体积必落帽内的证明，达到帽即需失败。

finish 的 JSON normalization/readback 修复逐字保留；先固定 JSON 表示，再 create-only 保存、全文读回、完整库存、再次 hash、磁盘最终门和 stdout 后 deadline。late failure 不清除 prior first_error，独立 FINALIZATION_FAILED 与非零退出仍保留。主循环普通 require/IO 异常也锁存 primary，cleanup 不覆盖。

## 最终边界

本轮不修改任何冻结源、不运行新案例。审阅支持 Root 在保持本包精确身份和原预算时继续其唯一实际执行流程；本报告本身不替代 H 终态、17 个实际命名结果、八 receipt 与全部末次身份/库存核验。生产神经 backend、真实 MAC、decoder completion 和完整 policy law 均仍不在该 Rust 有限检查的证明范围。
