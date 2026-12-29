# 有限X11效果探针的独立复核

日期：2026-12-29。只读审阅 `/tmp/hcsn_85cbbb4d4f72/device_effect_probe` 的源码、冻结协议、上传包、启动回执和已执行输出；没有再次执行GUI实验，没有更改v3源码。

## 结论

保存证据支持：冻结HCSN/HIA模型在明确结构化观测合同下输出OBSERVE→ACT，实际触发隔离Xvfb中的X11按键，独立Tk进程从真实输入框读到指定文本并提交。这是**一个预先定义表单任务的真实桌面效果接入**，不是通用屏幕理解、自由任务规划、手机控制、完整Agentd采用或RSI质量完成。

## 实际模型动作门

脚本从`model.step(event,state)`返回值读取action，只有OBSERVE分支成功读取已存在且为空的测试表单后，ACT分支才执行命令；ACT之前未观察会抛出错误。ACT/WAIT/OBSERVE/STOP映射来自冻结模型Decision四项的argmax，没有把所需OBSERVE→ACT动作序列直接填入模型结果。协议仅规定有限允许动作、观察前后的uncertainty和验收序列。

保存的第一步Decision为约`[0.2000002861,0,0.4000000358,-0.9499999881]`，argmax确为OBSERVE；第二步为约`[0.2005755901,0,-0.5999999642,-0.9499999881]`，argmax确为ACT。独立按数值重算两次argmax均与EVENTS一致。父权重仅在相同初始事件上做了一次反事实调用，输出ACT；没有让父权重实际执行另一遍GUI任务，不能将它称为完整父模型UI对照运行。

观测risk/evidence/progress/budget及uncertainty变化由显式测试合同给出，并非从截图推断。输入文字和三个具体xdotool操作由宿主脚本指定；模型决定观察/执行门，不声称自身生成了文字、鼠标坐标或通用动作程序。

## 效果与收据

REMOTE_RECEIPT保存的真实命令使用`/usr/bin/xvfb-run --auto-servernum --server-args=-screen 0 800x600x24 -nolisten tcp`启动新显示，退出码0。脚本要求唯一精确标题窗口；三条效果命令均指向窗口2097184，分别为windowfocus、type、Return，退出码均0。

独立Tk子进程的`gui_receipt.json`读取`entry.get()`，收到`hepta hcsn 85cbbb ready`。按键记录包含23个文字/空格KeyPress及最后一个Return，共24个。复核重建字符序列与输入框文本、协议expected_text三者相同；时间戳严格递增，提交收据晚于Return，文本SHA256相符。Return由具体绑定中的实际event记录，避免Tk具体绑定覆盖通用KeyPress时漏记。

源manifest的12份文件、92,726字节与本地冻结输入逐份相符。native调用记录共42项且status全0：renewal_step=3、dense_readout=3、lowpass_q24=36。这包含编辑后模型两步和父模型反事实一步，不能写成42个模型任务。ELF身份与冻结native/build.json相同。脚本比较执行前后实际内存权重字节相同，并记录optimizer_steps=0、backward_calls=0、gpu_used=false。

执行归档SHA256为`b5a4b59e7f686861cbbf2b7f0a14a2703a68a215137a9536980bb331835e49ee`，与远端回执一致；归档10个条目与本地解压后的字节逐份相同。RESULT与冻结PROTOCOL摘要一致。

| 输出 | SHA256 |
|---|---|
| RESULT.json | 4dfaa80a574436619387f88bdf0df35848e87bf411116fd8a48937e5c5ebd9a5 |
| EVENTS.json | 37968d66d4a4fbc191d6c96c3e348e35888fc99a50030755711070e583bd43c2 |
| EFFECTS.json | 51cc87aec7511cdc9be783a65703a684bd92ddf4f7a9ca7eefca929641dc508b |
| gui_receipt.json | 739d8abd7a6517faf0633ecbef63c6f9ac7504c5291f794d1e4177ed941d2db2 |

本次审阅没有重跑远端实验。截图是否可见不作为动作效果的唯一证据；上述进程、命令、按键和输入框收据共同支持有限结论。若最终说明保持当前协议的范围，无需修改模型或动作脚本。
