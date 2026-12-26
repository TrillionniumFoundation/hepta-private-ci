# PEN 原始科学输出的回执快照修复与只读保全

## 已确认的缺陷

原科学 H `1a2b1adfb7d-d253-2e25b` 的退出码仍为 1；其来源为正常提交 `ecc891fb6f40b240c5f437f3d458370053d4f251`。原 `pen_checks.py` 的 `Meter.report()` 直接把 `self.samples` 放入返回字典。Owner 写出原 receipt 后，入口的末次 `meter.sample()` 向同一个列表追加一项，因此 RESULT 中的两份内存回执变成两项；原 receipt 文件仍为一项。

完整读取原 RESULT 与两份原 receipt 后，逐字段比较的唯一差异都是 `.disk_measurement.samples.length: 1 -> 2`。新增项严格等于 RESULT.disk 的末项。两份原 Owner 文件的 returncode=0、wait/ECHILD/group absent/双 EOF 门均为 true。此结论不把原实验 exit1 改成 exit0。

最小源修复仅对已有 JSON 可序列化 samples 建立独立值快照；不改 Meter.sample、原 Owner、科学目标、菜单、数据或任何成功门。它阻断之后的 append、已有行/嵌套 first_error 修改及调用方对返回对象的修改。返回值仍是可变 Python 对象；“快照”指与 Meter 的后续修改脱离，不是假称 frozen 类型。

精确补丁为一 hunk、+3/−1。六个新纯用例仅调用实际修订 Meter.report 八次，没有 sample/文件/Owner/模型调用；覆盖空样本、末项追加、部分失败嵌套错误、反向修改、两 Owner 已序列化回执，以及 96 项上界。全部仅 source，未执行；不重放原八资格。

## 负面质量保持

FIT/QUALITY 已从 `ecc0fceb7bf7c64b37788bc76e6046df90f62bdd` 全文读取，字节长度/SHA 与原 MANIFEST 全等。保存错误计数按原四臂为 [59,232]、[230,232]、[230,41]、[144,120]；learned 的菜单计数为 [113,2,141]。第二输出的同 μ 错误支持为 **40625/131072 > 0**，因此原 `quality_passed=false` 必须保留。正的联合 CE 改善不会抵消这一门。没有重算 exp、拟合、输出或政策。

## 一次固定只读保全

原 MANIFEST.files 是 29 件；加原 MANIFEST 自身和 8 个 Owner argv/stdin/stderr/receipt，共 **38 原生文件、19,559,544 B**。另加入原 H_STATUS 和 ROOT_PREFIX_SCOPE 原文，归档共 40 成员。两 argv 预期 pin 来自固定写入器与实际参数的字节重建，尚未冒称宿主实读；本次必须严格匹配，否则失败。

固定 packager 先认证全部来源、执行六例，再完整读取 38 原件。reconciler 核所有 pin 和原失败字段，并只在临时解析对象中加入已保存的 final sample 作相等比较。原文件与原 RESULT 均不写回。16/8 个 shard 按原顺序，加原 RESULT 保存的 raw footer 字节，必须严格恢复两次 Owner 观察的完整 stdout SHA/长度；不是把 JSON 重新序列化后声称原字相同。

归档使用固定 USTAR 顺序/普通成员/元数据，再作 `gzip.compress(..., compresslevel=6, mtime=0)`。完整解压后先核 tar 原字，再逐 40 成员原字核对。原 tar 为 19,599,360 B；压缩实际字节数保持 null，待实际产生。新目录仅 create-only 写 `ORIGINALS.tar.gz`、RESULT、MANIFEST。全部来源、38 原件及固定解释器需末次完整 hash/metadata 相同；原目录白名单同一。metadata 相等不包含 atime，也不声称排除了全局未知 writer。

## 预算和失败边界

固定支持请求是 120 秒 H、90 秒工作、110 秒收尾，512 MiB、CPU100；这不是已实测足够。bootstrap 和原 byte reader 合计限制 96 MiB returned bytes、256 个逻辑 read 调用、128 次读打开。保守字节预约 82,204,736 B；正常完整读取上界 250 次 read，包含压缩归档按 24 MiB 上限的读回。逻辑请求长度上界另为 256 MiB，不混同 returned-byte 计数或系统 syscall 数。Python import/startup I/O 不冒称已被该自定义账全面计入；本支持任务也不冒用旧数值 Epoch 为新完整 stdlib 身份认证。

三个新文件总 payload 上限 26,279,936 B，小于 32 MiB 写帽，最多 4 次 write 预算，正常 3 次。每个输出均完整读回。USTAR/gzip/原件仅在内存中处理；不存在 host 解包写入原目录。所有创建失败/预算耗尽保留已写前缀，不覆盖、清空、重放或另换 key 自动重试；晚期失败以实际 H/EOF/新 manifest 和 stdout 为准，不能只据较早 RESULT.passed。

新支持成功只代表来源与字节对账及归档成功。它的 RESULT 明确保留 `original_H_exit_code=1`、`original_quality_passed=false`、`whole_experiment_accepted=false`。原 5888 sessions/35328 points/5888 paid heads/1 ridge/2 certified exp 一次结果不重放。
