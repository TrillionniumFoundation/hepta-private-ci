# a34：原完整检查点任务失败原件与独立字节复核
本包保留 provider a34cdc91-3ed2-4e77-8119-eae243fd431c 的完整325成员证据归档。来源是固定 source commit 2946ab228c5cf3357a45c5f5b0670540214eecdf；这里没有重新运行模型。

## 实际结果
原控制 run 曾正常返回 unknown/ReadTimeout；随后同一 job 的正常 refresh 得到 fresh failed/exit 1、cloud_execution_stopped=true、submit_attempts=1。控制命令 exit 0 与科学 exit 1 分开保留。
首错是 imports 闭包对 /usr/local/cuda-13.0/targets/x86_64-linux/lib/libcudart.so.13.0.96 可执行映射的来源拒绝。文件在原 OS 根之外；其实际完整字节身份没有保存，不能按版本名推定来自官方 wheel。
本轮5个 /dev/zero 共享匿名数据区域和 Reference 探针均通过，探针已关闭。前次共享匿名失败与修复资格保持原历史，不回填结果。

## 已到与未到
36 required imports、完整 Torch wire/overlay、111分发记录以及6381已观察文件等局部门有实际证据；关闭时 known files 仍一致。两次声明的初始化子进程已观察，policy violations=[]；3次 rapidfuzz native 检查实际执行。
导入闭包整体未通过，尚未进入独立 native ABI、meta/frontend、权重流、READY或文本请求。pre-ready 计数为 frontend 0 / neural 0，weight_files_written=0；actual_requests 与 actual_backbone_forwards 仍为 null，不能将 null 改成完整流程0或成功。
Worker约152.173055s，owned science约154.341143s，归档前outer约166.183052s，含归档约175.230289s，均为不同嵌套窗口，不能相加。OfficialWheels登记的199次HTTP响应体共2,757,541,691B，另有554,620,639B完整Torch wire；不是模型checkpoint权重下载。
Owner实际wait exit1、最终ECHILD、observed descendants=[]、timed_out=false；关闭错误列表为空。来源22件、freeze及30输入首末同一。

## 释放状态
正常release H1a2a5ba4852-d253-1741c实际exit2，FIXED_RUNTIME_NOT_FOUND。当前本地同key仍bound且无release_submit_attempts字段。错误发生在本次unassign之前；它只证明列表没有唯一匹配，不能据此写已释放成功或资源确定不存在。详见 CONTROL_REVIEW_ZH.md。

## 完整性与隐私范围
原归档3,779,620B / SHA256 6b5bff369304c41fee406f91c8cd87f9c476599e59a160207c20e33950df4019。分片只为发布传输，按 ARCHIVE_PARTS.json 顺序拼接恢复原字节，不重新压缩。
325普通成员、26,554,154展开字节；外层324项与science260项manifest全部逐件核同。RAW_IDENTITIES.json列全部原件身份；原完整包和独立解包继续保存在ROG。
本包不含账户credentials、session store、原H私有回包或同key provisioning JSON。该科学archive的全部325原件保留，未作内容删选；人工核对成员角色，并对232元数据文件作有限敏感字段筛查，未发现会话凭据。此筛查不声称是通用秘密检测证明。
SOURCE_ONLY_CUDA_PLAN_ZH.md是未执行的来源方案；未改生产门、未扩大/usr/local允许范围、未执行新metadata或云任务。
