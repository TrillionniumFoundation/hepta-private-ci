# Diagnostic producer 与冷输入的独立审查

审查的最终 operational pins：

- producer template：`e0ce78fd684c01b44261750ada5f930dbced1728954c09150980b54262ff3175`，456 行。
- cold-input helper：`b0d863bf07dcdef07a34dc36b3f2117bd70e32dd8d0dcbf382d4d39c6d6e588a`，258 行。
- 科学 source 保持 `38fcd59c668c58d621a9d42460949e6c6f687f8ddb29cd42a4d743b4c9e4a9f2`，
  protocol 保持 `858cd3ef9a903cb9be227c6352f245ffe238066ded0350ac5355309805b68443`。

已保存完整源码快照，全文阅读原版本并审查最终差异；没有修改 operational
或科学源码，没有实例化 source CONFIG、调用 main、网络、provider 或模型。
本结论是 producer/cold 的静态与局部文件系统核验，不是实际挂载成功、
科学成功、完整 provider 导出准入或执行 GO。后置 retainer/原任务账本另审。

## 1. 科学入口与原任务绑定

producer 先核 sealed protocol/source、完整五部分资格、执行计划、原 logical
key、固定 ancestor 与 step/arm，再读取 immutable base/qualified archives。
传给科学 outer 的参数逐项对照其真实 argparse 接口；没有缺项、改名或
向不存在的 CLI 选项传值。completed step 控制 predecessor 与 cohort 输入
是否出现，初始 anchor 与完整续训 checkpoint 的职责没有混淆。

私有冷输入先于任何 Torch import。selected subtree 必须与原 provider
COLLECT 绑定的完整 working-artifact 集合逐字节相同；未知、重复、链接、
特殊或不可读项阻断准入。版本证据是显式 `owner/slug/1` source intent 加
原 version 1 全部 artifact byte identity，`provider_reported_mount_version`
明确为 null，没有捏造服务端实际版本 metadata。

原 execution manifest、26 分片的顺序/offset/大小/hash、整个 archive、
完整 raw index/exact set、每个文件及 checkpoint 都被重核。已验证的父
archive/raw 重建保留在当前 task-owned workspace，并全部计入存储；父完整
证据仍在原已准入任务独立保全，因此新 export 可以按协议只携带消费的
checkpoint/STEP/TASK/sidecar 和精确引用，不递归复制所有祖先 raw。

controller 在 collection 后产生的 ADMITTED_TASK/COHORT_READY 只通过
下一 original CONFIG 内的完整原字节加 SHA 携带；checkpoint/STEP/TASK
来自实际 mounted archive。checksum 与后续纯文件语义门都存在，两种渠道
没有互相假冒。failure/UNKNOWN 原任务不因此获得新 key 重做权限。

## 2. 实际发现并关闭的两类问题

最初 cold `os.walk` 没有 onerror，可能静默略过不可读目录；失败保全同样
可能空列表后以 all() 得到 true。最终 mounted inventory 显式记录 walk、
lstat、read、symlink-directory 和 special 错误，准入要求零问题；失败
保全会记录不可保全项，不把它们叫作完整成功。owned raw inventory 同样
改成严格 os.walk/lstat；tar 使用该完整 inventory 的成员列表，不再另做
可能静默略过目录的 rglob 选择。

最初 producer 将不存在的 MOUNT_OBSERVATION 对应 mounted bytes 写成 0。
inventory 尚未完成时实际占用应为 unknown。最终 helper 写出
`inventory_complete`；缺失或不完整时，actual mounted bytes 与完整 storage
total 均为 null，只保留已知 lower bound，并把 within-budget 判据置 false。
这也适用于记录了部分可读文件但目录遍历仍失败的情况。

对这两类实际风险，本审查执行了五项纯 stdlib 本地检查：

1. 人为注入目录 scandir PermissionError，mounted inventory 保留错误且
   返回的字节和仅为已知 lower bound。
2. 同一目录错误在 owned inventory 中传播，不生成完整 raw inventory。
3. failure handler 保留原 cold prefix 与可读 mount 文件，记录未读目录，
   `all_readable_regular_mount_files_copied` 为 false。
4. 目录 symlink 被记录，并被 owned inventory 拒绝。
5. 不存在的 mount 给出 scan error，不是一个已完整扫描的空目录。

五项全部通过，收据 `FILESYSTEM_BOUNDARY_CHECK.json` SHA-256 为
`35d374dcfbded639b64622a33df86264994894ba706319134524add32b6c3133`。
这是局部文件系统核验，没有真实 Kaggle mount、随机采样、Torch 或神经调用。

审查过程中另有一条已撤回的 reviewer 误报：曾把 main 完成前的旧 header
与新 main 段混合，误报缺 base64 import。固定快照的原 `93a0afec...`
与最终版本均有该 import，没有为此修改源码；后续采用完整 pinned 快照。

## 3. 费用、失败与后置准入范围

科学 child 从剩余时间窗启动，单独 process group，可超时终止；此前
下载、反序列化前检查及冷输入的耗时占同一总窗口。成功或失败 stdout、
stderr、argv、启动意图、实际 pid、返回码和失败 traceback 都纳入 raw。
缺 TASK 不能反推零 optimizer 更新，科学 outer 自身保留 observed progress。

127 MiB archive 界先为完整 128 MiB export 留出 1 MiB metadata；reserve
明确不是实际测量。完整 archive 不因超预算而裁剪；超限保存完整归档并
保持 unadmitted。全部 mounts、workspace、working export、父重建与额外
消费副本都有存储计量，2 GiB 是准入界，没有冒称文件系统硬 quota。

最后的 provider-generated manifest/stdout 和 collector 元数据尚需原任务
retainer 实测；生产者写出的 `whole_provider_export_accepted_here=False`
与 `scientific_qualification_claimed=False` 是正确边界。retainer 仍须核
完整所有导出字节/文件数、postmetadata storage、原 provider identity、
原唯一任务账本与科学原件，不能只看 child exit 0 或本静态审查。

最终 producer/cold pins 未发现新的静态接口阻断。正式 source 实例化、
原 provider dispatch、实际 cold input、神经更新和完整后置准入均不由
本收据声称已经完成。
