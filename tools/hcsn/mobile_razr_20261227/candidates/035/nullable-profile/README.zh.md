# 035：工作资料空进程 Activity 识别与真实 N1 恢复

实际034的N1恢复曾在 PHYSICAL_OMITTED_PROFILE_PROCESS_MISSING 失败。真实快照中的 browser 子Activity仍在任务中，app=null、mClientVisible=true，并有一个起始快照诊断引用。本修复分别保留这些状态；没有借用父Activity进程，也没有把快照引用改写成“历史”或“资源已不存在”。

仅替换 PublicOwnGroupPhysicalFence 的 requireOmittedProfileActivityProcesses，其他90个方法保留原actual034语义。新增分支继续核对完整AM集合、任务/用户/UID/affinity/dataDir、父子身份、窗口归属以及AM/WM快照引用一致性。完整WindowState、owner、目标及当前资源检查仍由原调用链完成。

HOST回放共28项。原actual034精确复现进程缺失拒绝；候选接受实际nullable子记录及既有TaskFragment情况，异常用户、状态、窗口、重复进程、快照引用等按预期拒绝。原始dump仅保留在授权HOST，发布文件不包含无关邀请URI。

## 已完成的一次实际恢复

current034-r3 的新request尾0012绑定r2尾0011的五份真实失败原件，保留旧claim。根操作员只执行一次，job 1a2d7256139-2493-282d 以0退出、输出完整持久化，21条Phone命令。检查开始elapsed 1000791749，截止1000803749，原inode归档发生于1000796396。当前资源缺席证明93944 B，SHA256 24eabb6cabe2684b2bcf0be1b16356cccf70de44261e656de11147b5b92da0be。

active journal 已不存在，retired journal 与原件相同：3530 B，SHA256 02d2368334b39a2c91bf5d8981cb57c4b832d99bc4579b9d47f6b9865cd68b5d。原失败业务RESULT与旧r2恢复记录未变。物理输入、组件启动、任务删除、显示器变更、模型调用均为0。该结果关闭原N1运行记录的恢复阻断，没有把原失败业务改为成功。

## 仍在处理

随后原VD1062 release的旧HOST读取器在 general_reconcile 拒绝新typed结果：GeneralApp recovery client receipt differs。它只接受旧checker-client.v1；需明确验证本次fixed-N1-continuation.v2及其原证明。该次release没有输入，原结果保留，不通过伪造旧schema或删除历史绕过。

035新组合构建/独立验证继续进行，尚未签名安装。grouped6生产接入、真实App测试与权重编辑均另行记录，未由本提交声称完成。
