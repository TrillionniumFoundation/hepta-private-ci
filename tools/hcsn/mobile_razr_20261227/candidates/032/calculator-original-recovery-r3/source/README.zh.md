# 原 Calculator032 的清理专用控制界面

状态：HOST-only 资格通过；尚未创建手机控制界面、未发送恢复请求，不能声称任务已清理。只由 root 执行手机操作。

## 原任务与不变边界

- 只绑定 task d67be830b9f74c21b53f85d96575b074 / generation a267aa8b-6379-4a5f-a24a-a63fdb6e71cd / 只读 once 24409aac7e32bf053600e2f3b9d66246fbda6eaaee865c3ec1ef3c25273955fb。
- 原 STATE 34263 B / ec3440f26973b95af93bebc7b364c4e3e34518b511ff3805f87047bad264d1d5 保持原文件和所有值。原 90 秒业务租约不更新，旧外层 1058 的 900 秒租约不延长。
- 新独立 control 目录和新外层 helper 最多 900 秒只供 Hepta 普通恢复界面。原 App recover() 从同 active journal 获取 RecoveryPermit；不直接伪造 Binder、RPC、清理许可、或者旧 scope。
- 原 task 的 active journal、失败 terminal 和宿主链在每次原恢复 subject 检查中仍受旧 guard 约束。新建前，完整两用户 marker/服务/进程/物理屏检查只例外放行同一 10450 B journal、精确三原进程、1059/root1345/leaf3875。
- 既有原 PID/UID/PPID/完整 argv 与新读取 /proc start ticks、UID 四元组、inode、完整 NUL argv 比较。完整通知解析器及 32768 上限保留；只在新域的最终 busy 准入处允许这一原宿主链。
- 物理屏 0/1 禁止输入；只可点击新控制显示中的“清理所选应用后台空间”，或用原完整 AX 滚动谓词在此页面滚动。Open、选择应用、Start、Stop、通用任务清理、目标 App 输入均不提供。
- 任一旧 r1/r2 control 目录存在即拒绝新 r3，不用新域掩盖已尝试控制会话。

## 精确命令

唯一源：
/home/qq/hepta-razr-d1b5e200-controller032-cleanup-d67-r1/source-r3/cleanup_control032.py

首次由 root 运行一次：

python3 /home/qq/hepta-razr-d1b5e200-controller032-cleanup-d67-r1/source-r3/cleanup_control032.py create-cleanup-ui-once

后续只使用同一脚本和固定 source-r3/control：

python3 .../cleanup_control032.py capture

恢复按钮不在首屏时，以最新 INSPECTION 与其 PNG SHA、原始 AX viewport/非交互 TextView 锚点和四个明确坐标运行：

python3 .../cleanup_control032.py scroll-main --inspection /absolute/INSPECTION.json --frame-sha256 SHA --direction forward --viewport-bounds 'L T R B' --anchor-text '原始文本' --anchor-bounds 'L T R B' --x X --y Y --end-x X --end-y Y2

四坐标进入未修改 planned_swipe：竖直、全在视口内、64 到 480 px 内且受视口半高限制、DOWN 在已审非交互 TextView 内、不与交互子控件重叠。完整新帧与原帧 SHA 相同、窗口身份相同、1.5 秒最终 AX 门保留。

唯一普通恢复点击：

python3 .../cleanup_control032.py recover-original-once --inspection /absolute/INSPECTION.json --frame-sha256 SHA

该命令从所给原始 AX 中找唯一可见、enabled、clickable 的精确恢复按钮，计算中心后交原 tap 全部守卫。消费 inspection、保存一次意图、双 fresh subject、最终 AX、原输入时限与 return 状态保持。任何 armed/dispatch/未知结果后不重派。

捕获后，只有原恢复文件、原失败 terminal 不变、active journal 正式退休、原消费者两次新内层 absence 全通过，才允许：

python3 .../cleanup_control032.py release

release 仍是原新外层 helper 释放路径。新外层消失本身不证明原内层清理。未知/失败状态停住，不创建第二个 helper、不直接删除 journal、不清 NPU UNKNOWN 标记。

## 实际 HOST 证据

- r1 check 失败保留，r2 check/11 正向与 30 预期拒绝通过；r2 未覆盖滚动端点，这是后续已明确的接线缺陷。
- r3 job 1a2d484be0d-5600-3ee9：check-host exit0，HOST-QUALIFICATION.json 18 正向检查、33 预期拒绝，phone_calls=0。
- r3 用实际 scroll_main 完整方法和原 AX/手势谓词执行到输入准备边界，读取/owner 为显式 HOST fixture，stub 在 transport 前停止。缺 end_x/end_y 真实复现原 integer coordinates required；四 CLI 坐标通过到 input_token，物理显示/越界/反方向仍拒绝。它不是手机滚动资格。
- 同时验证 wrapper 保留 create() 期待的 before-create-control.json 原字节副本，不丢原 other-domains 原件。
- actual032 未改 JAR：三份原始 Recents 在 OwnedPair → inspectOwnedRecents 均通过，相同原件的未绑定 discovery 复现首错。ScopeContextProbe 的 target-wire 来自实际原件，TaskInfo/Binder/token 为 HOST fixture；这不赋手机权限。真正 retainedCleanupSample 必须现场从原句柄和 fresh census 重新验证。

ADAPTATION-DIFF.diff 是原 frozen032 四个方法的完整差异；完整新接线在 cleanup_control032.py。原单次 create/tap/release 与私有文件证据都继续落盘；没有自动重试。
