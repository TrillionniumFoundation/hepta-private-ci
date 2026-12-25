# retire_apply.py 限定源码审计

结论：固定旧 v1/v5 registry/src/root0 包退休流程中，未见正常路径确定性 bug、删除范围扩大或直接父目录 metadata 更新错误。未执行候选、H、宿主清理、Cargo 或 Git ref；已声明的 POSIX 无 conditional-inode-unlink 边界不作为新发现。

## 来源与审阅范围

retire_apply.py，blob 5521bd715a4c7018564197df22f15ac62b05618e，38301 B，764 行，SHA256 e181a8f22cfd6bf9c2522d63fa8324bde0033898806ea70ea996a79d2d3e2a1f。全文静读。
本审未重读实际 AUTH/probe、未枚举宿主目录；不预称空间已释放、当前metadata仍相同或时限内一定完成。

## 固定范围

14–16、673–675行将版本限定为1或5，来源固定为旧cache及对应probe。261–324行核source、AUTH全文hash、精确字段、limits与原probe状态。probe exit1可以保留，但选中包必须各自有完整独立验证记录。

321–388行固定root列表、只消费root0及显式selected集，拒重复成员、不安全相对名、非普通类型，重新拼合source_set_sha256。archive固定在cache/REGISTRY/name.crate，删除目标固定在src/REGISTRY/name；操作表不删除archive、src或registry根。

409–443行重枚举完整成员集合，核目录stamp、每文件SHA/stamp、单链接及同文件系统，随后完整读保留archive。源树中的.cargo-ok/.cargo-checksum.json可随选中包删除；保留的是CARGO_GENERATED.jsonl内的完整raw和archives。362–376行核raw与原pin，没有将raw保留误作这两个源文件不删。

## 正常顺序与metadata

483–486行先删全部文件，再按目录深度倒序rmdir，空相对名包根最后处理。intent只取原device/inode；实际完整stamp取最新DIR_NOW。

524–541行从已核registry fd逐级O_NOFOLLOW打开父目录并核当前stamp。547–608行在intent持久化前后核name/object/parent，文件最后完整hash、目录核空；namespace返回后核所持inode nlink=0，fsync父目录，核父身份未变及rmdir对应nlink减1，然后更新直接父DIR_NOW。删除包根则更新registry_metadata。

文件删除只改变直接父目录项；子目录内容改变不需刷新所有祖先。子目录rmdir会更新直接父目录，所以后续父目录rmdir使用最新stamp。已删对象的旧DIR_NOW不会再次被用作目标。

637–655行每操作核registry路径与当前stamp，末端确认包名消失、archives全文SHA/stamp不变、src父根与固定来源/AUTH/proof不变。没有写archive或保留raw记录的路径。

## 预算、日志与失败

112–134行每次read先检查当前剩余byte/call帽，按声明size读取并用1字节EOF检查增长，前后fstat相同。read_bytes记录实际返回字节，不声称累计请求字节。每文件64MiB/report32MiB及总8GiB读帽保留。

482–518行在首个删除前计算全部intent+done长度；写VALIDATION后重新检查header+全journal可容纳，并保留1MiB最终报告空间。Log.put逐次检查总32MiB剩余写预算，短写按实际返回量累计。命名操作计数不冒充全部OS或CPU指令。

580–610行顺序为intent fsync、namespace调用、所持inode观察、parent fsync、done fsync。pending区分调用未返回/已返回/inode解除链接，confirmed仅在done持久写后增加。已经删除但后检查或日志失败时保持partial并停止，没有自动重放或回滚。

RESULT/manifest的passed是最后报告收尾前的状态；若随后关闭日志或最终目录fsync失败，final_error/cleanup_errors及最终退出码会报告。753–760行completed、退出0和完整stdout的final_error=null才是最终成功条件，不能单读RESULT.passed代替外层H终态。此为现有分层日志语义，不是正常路径阻断。

removed_logical_file_bytes/removed_file_512_blocks只在确认操作后累计；free_disk_bytes_not_measured=true明确保留，未把逻辑累计量冒作现场空闲空间。

## 限定结论

源符合固定授权域、先完整核验再变更和逐步可核partial语义。230/238/240秒及固定预算可能导致partial结束；本审没有具体AUTH选择及字节总量，不另造预算必足证明。无需因本次静审修改冻结源，实际事实仍待Root唯一执行和完整收尾记录。
