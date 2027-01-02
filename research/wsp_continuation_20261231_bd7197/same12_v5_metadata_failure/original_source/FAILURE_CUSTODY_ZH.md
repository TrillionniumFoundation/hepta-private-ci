# 成功与失败保全
每个 intent、返回和候选摘要均写分段 JSONL 并 fsync。只有成功返回的操作增加 completed；attempt 单独保留。若库函数内停止，内部部分操作不能冒称完整返回。
普通算法 LimitStop：该臂 INCOMPLETE_IDENTITY；另一臂可以继续，结果明确 INCOMPLETE_NOT_COMPARABLE。数据/代数不变量/文件额度错误：整个 worker FAILED，不能把它当一个已比较的质量结果。
ALRM/XCPU/TERM 的 worker handler 直接 _exit，可能无末尾 terminal；只依赖此前持久前缀和实际外层。owner WNOWAIT 观察仍持有 leader 时 killpg，再 waitpid；Popen 登记和 reap 登记均屏蔽 ALRM/XCPU/TERM，worker 安装资源与 handler 后解除三者继承屏蔽。
父观察 worker 退出时先记真实 elapsed，完成观察≥525s也拒成功。日志退出后再核各1MiB。runtime AFTER、差异、entry 自身及输入/源 after 都先保存，再拒绝身份差。
正常到达末尾会保存完整目录 manifest（自排除）并再计包含manifest的总文件/字节数，然后八 ZIP_STORED parts+一个重组索引，每片<4MiB，全部<32MiB。原成员完整 SHA、分块 SHA、offset、CRC 都保存。
若 owner/外层硬终止，可能没有全部parts/index，或只有原目录前缀。Root 必须保全 available 原目录、stdout/stderr、真实外层返回；只能声明实际收回范围，不能从 intended_exit 或内部 success 推断外部完成，也不能将缺失包补称原件。
保留 metadata、science、packaging、external 各身份。source-only 当前无任何实际科学成功/失败；以前v3临时草稿丢失、v4未执行历史另列。生产采用/交易权限始终 false。
