# C29 最终发布原件与远端回读

C29 已在 2026-12-31 16:09:50.442383 UTC 正常快进至既有分支 `feature/chain-native-cluster-review-20261227-f83`。精确父链：`ee99419a7c773f9d1ca1d940faf5bd7b0031915a` → `3a73a665400a33dfbb79c9168b548c4dbb6cc405` → `f47dd87a23cb8ab9793c5afcb94f21e2d468a70f`。原始 author/committer、UTC +0000 时间、两棵树和两份 raw commit 全部保留；没有 force、新远端分支或 main 改写。

`NATIVE_PUBLICATION_V1.json` 与 `native-exact-ff-push.*.log` 是真实发布回执及 stdout/stderr。`REMOTE_OBJECT_READBACK.json` 和 `GITHUB_ORIGINAL_READBACK_RESPONSES.json` 保存 GitHub 独立回读：远端分支头、父链、树身份及 17 个完整 Git blob ID 一致。SHA256 在原生导入的完整文件字节上验证；远端用 GitHub 返回的完整 Git blob 身份绑定，不把文本片段当作完整文件 SHA256 的来源。

本包同时保留 API tree POST 超时与第一次原生准备身份查询断言失败的实际回执。前者潜在不可达对象写入效果未知，但客户端未继续 commit/ref 阶段；后者没有保存该次 gh identity 查询的实际输出，所以不推断网络或账户根因。后续独立 identity 回执为 ProfHepta；原生完整对象导入与受 expected-parent 守卫约束的普通快进成功。实际成功不覆盖旧失败。

完整工程证据为另一个独立原包 `Chain_C29_Engineering_Continuation_20261231_Evidence.zip`，3,765,457 B，SHA256 `f844671429720f48864749069aa81b568f70050fa06a6db18f90d5280e6d1fa1`，115 成员；云端已核验 114 个 manifest 项与 ZIP CRC。该包保持生成时尚未推送的历史字段。这里补充最终发布状态，不重写原包。

限定功能控制为 22+15+44+206=287 项，限定 Clippy 在精确元数据提交 f47 退出 0。主包保留三次此前 Clippy 失败、一次精确 blob fetch 失败及原 source 任务历史未知和正式 fencing。没有把这些历史失败改记为通过，也没有重跑实验或门槛。

资格保持 `PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO`，production=false。整套研究 runner、密码攻击或困难性研究、fuzz 目标均未执行；本次不代表全 PR CI、prospective merge、生产采用、模型收益或独立 operator 资格通过。

`original-remote-native-archive.zip` 是 Mac 生成的 58,152 B 原始发布附件，SHA256 `81ea2d8f967968bf57ea49992fade6539f0ecbf0bd3b54129d7b0ef957219c28`。其日志也在本包平铺，方便查阅。由于原始 GitHub 回应超过远程进程 stdin 上限，完整 17 文件原始连接器回应在云端装配阶段追加；未重做远端读取或发布。原远端附件与 manifest 均按原字节保留。

`OMITTED_DUPLICATES.json` 明示只引用而未重复装入的全量主包、原生 bundle、完整 Git payload 与重复 blob 输出。`MEMBER_MANIFEST.json` 为本最终包除清单自身外的逐项大小和 SHA256。
