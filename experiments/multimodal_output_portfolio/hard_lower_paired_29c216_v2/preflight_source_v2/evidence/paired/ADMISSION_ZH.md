# 根实际接线与准入

## 源码准备

原始包所有成员列在新 SOURCE_MANIFEST；完整 SOURCE_ONLY.zip 只打一次。准备入口验证ZIP全SHA、全部成员CRC/EOF/SHA、完整MF及自身源身份，再create-only写入新 `source_package`，最后仅AST/compile。拒绝已存在destination，不覆盖任何旧包。失败结果给已安装前缀，不自动再试。

本地 canonical 路径是 shm 的 symlink；源包内容不依赖它。远端 `source_package` 是实际普通目录，每个文件单链接普通文件。公开原inputs和native/checkpoint/export路径仍按旧metadata；不能通过改路径/源身份偷换backend。若未来需要迁址，应另显式版本。

准备模板的 `incoming/prepare_install.py` 必须与包内 installer 完整同字，`incoming/SOURCE_ONLY.zip` 必须与交接完整ZIP同SHA；这两个上传及父目录创建是根的 source-only 准备操作。模板仅给正式 normal 的形状，不承诺所选服务已接纳3800s/3GiB额度。科学入口使用 `-I -B`；线程数环境变量明列，`-I` 会忽略 `PYTHONHASHSEED`，因此不声称通过该变量固定了哈希随机种子。

## Root run binding

根按新模板创建不同文件 `ROOT_RUN_BINDING.json`，填真实新sourceMF、已发布commit、实际源审原件path/bytes/SHA与本次output路径。`source_review_passed` 和 `scientific_start_authorized_by_root` 必须由根实际审查作出；模板为空会拒绝。本包不自授准入，也不能证明外部全局没有同key作业，唯一START由根控制。

入口分别核两份原science/独立reader normal：Joint使用原schema的`script_streams/full_archive_identity`；Direct使用其真实`streams/final_original_return`，不猜字段。新lower纯8 normal/103member archive完整原字准入。本包只继承前两份normal与旧target loader实际readback，不冒称作者再次下载了它们287MB/197MB原档。

每臂候选import前，核新完整MF、旧base128951…、lower2c784…、原环境身份、实际root审查；禁止额外未列Python/.pyc/.so或__pycache__遮蔽。新的loaded-files记录与选定环境lock并列，范围不扩大。

完整旧58数组NPZ、base/kernel和16public原件在真正未来运行才读。新target cache只读固定旧3导出并保全原返回；不读取七视频、不重新encoder、不读取原private descriptor/payload。root工具准备/源复制IO不是科学 target_reads；所有真实导出消费独立列账。

## Actual后接收

根需保存当前正式 normal 的完整 REQUEST/START/STATUS/LOGS `CallToolResult` 外层与解包全两流原字，并逐字段核success/exit0/complete/durable/no-retry、实际key/request digest。outer无法预知这些平台返回，不会自行编造job id或给自己正常作业授权。

成功必要项是两math、两独立reader、matched pair、两完整math档及control档全部实际通过；receipt还须与根正常作业原件和全部SHA绑定。`RESULT.before_archive`只能说明归档前状态，最终以RECEIPT及归档读回为准。

发生失败时保留原normal、全部已完成return/NPZ/hard输出/部分archive与原错误，不改label，不根据结果换步长或重新启动。后续修复必须新源/新profile/新key与累计工作账；本profile没有自动retry。

## V2 历史 normal 的原表示

四份 Joint/Direct normal STATUS/LOGS 仍按 tool.content 单text封套解析；已完成 pure8 的 STATUS/LOGS 是平坦 JSON，固定调用点显式声明 flat-json。两种都保留原 bytes/SHA，使用相同成功、完整两流、EOF/durable/no-retry门。不存在自动尝试两种格式或给平坦原件制造封套。
