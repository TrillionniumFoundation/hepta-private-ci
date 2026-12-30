# 恢复范围与不变量

1. 输入不是任意 repair 清单。运行时固定原 job、14 份完整来源 SHA、源 manifest、ZIP、原 installer 和原 stdin 身份；原 source ZIP 给出唯一 657 件集合和顺序。原启动的 u64 request fingerprint 由 Python JSON 保留，不经过 JavaScript 数值重序列化。
2. 在任何目标 source 写入前，全部 transport/member/AST 和所有已有 source 身份已核。初始 source 集合只能是 sorted members 的前 563 或前 564，且第 564 件唯一为完整 0444 空文件。其余 93 件必须不存在。任何已有文件缺失、外来项、symlink、额外 hard link、错权限或错字节均导致拒绝。
3. 仅 source 缺件、新必需目录及原 SOURCE_ORIGINALS.zip 的缺失目标可写。文件 O_EXCL，原目录身份核对；新文件完整写入后才 fchmod/fsync。已有 source、staging、link、原失败 receipt 永不 chmod/write/delete。空文件可已有但不会重新创建。
4. 新增源文件写入额度先登记且不可退款，证据文件名和字节额度也在 O_EXCL 前登记且不可退款。任何中断产生的部分文件留存，当前程序不尝试覆盖修补。后续若需再恢复，须另行审阅实际前缀。
5. 完成的源成员写后读回；所有源目录同步后两遍整树读回，并核已有源文件 token 不变、新源文件 token 与写后相同。未增加项的已有目录 token 不变，其他已有目录的 dev/inode/mode/owner 不变；两次最终完整目录 token 相同。
6. 原完整 ZIP 独立发布并全字读回；全部原 staging 十件在结束时再次全字/token 对照。home 仅新增原 ZIP，data 根和其中 link 整体不变。同步不会被冒作无条件跨卷原子提交。
7. 工作 soft timeout 只建立一次 close deadline；hard close handler 不抛可被 except 吞下的异常。所有路径都受同一绝对关闭上限，保全错误独立进入 closing_errors。硬退出可能留下未封全的证据，退出码不得据此解释为源安装成功。
8. 新 receipt 只能报告新 recovery。原 exit 1、原 stdout、旧期限和旧源身份完全保留；不存在科学、模型、native、candidate 调用或分支更新。

## 明确前提

根派发期间同一目标 namespace 不得被另一个写者使用；原 installer 已有固定的完整终态失败证据。文件身份门与 O_EXCL 能拒绝已观测的替换和冲突，不宣称防御同 UID 恶意并发者在检查间瞬时替换再还原。新 carrier 不以此推断任何既往清理原因。

输出目录应全新。若该 key 已有 job，按平台同 key 原任务观察规则处理；程序不提供续跑、覆盖、清理或重试模式。源码只为此固定失败记录设计。
