# 固定有理质量贡献诊断：执行合同草案

本文件冻结运算菜单与可搬运接口，不是一次 process_start 请求。只有 ROOT 在完整接收原独立 receiver 的正常原件、补齐 INPUT 并全文核对后，才可另行发出唯一运行请求。当前 INPUT.template.json 的 concrete=false、template schema 以及两个未绑定原件会阻止执行。本包未运行任何数学程序、候选、模型、codec、求解器或 H。

## 输入布局与 provider 接口

实际命令接口是：

`python decompose_quality.py --input <实际输入目录>/INPUT.json --input-sha256 <完整 INPUT SHA256>`

源码不依赖已知的 /content job 名称，也不依赖 desktop 路径。ROOT 的薄入口仅按已复核官方 HEPTA_PRIVATE_INPUT_ROOT 定位平面输入目录，核源码与 INPUT 字节身份，设置原 argv，再以 runpy 加载此冻结源码。薄入口单独受 ROOT 审阅；本源码不调用 provider、不读取账户数据，不要求 Torch 或原神经数值解释器。

INPUT.runtime_root_from 必须等于 input_parent_parent。程序把实际 --input 的父目录作为 inputs，把其父目录作为本次 task root，并要求目录名恰为 inputs。输入中的依赖只允许一个平面 basename。全部七个消费文件均在这个 inputs 目录：

1. INPUT.json。
2. decompose_quality.py。
3. ROOT_NORMAL.json。
4. RECEIVER_MANIFEST.json。
5. RECEIVER_RESULT.json。
6. RATIONAL_AND_QUALITY.json。
7. STRUCTURE_AND_DECISION.json。

后三份原报告与 manifest 必须逐字复制；改名不改内容。报告内原 desktop 路径保留为历史身份，不打开。32 棵树及 checkpoint 的历史身份表内嵌于 INPUT，完整 canonical SHA 固定为 d845ab96d950d37682698d65a69fee1be08f929166cf9ae40b97368b538d53b7。它由已完整读取的原 receiver INPUT 和原 producer manifest 纯元数据提取；原 ZIP 不需重新复制或解码。

原正常终态工具响应以完整 UTF-8 字符串内嵌 INPUT，连同原 bytes/SHA；程序先核字节，再核 job_id、exit0、succeeded、durable/output_complete/terminal confirmed 与非 timeout/cancel/retry。不得用手工摘要冒充该原件。ROOT_NORMAL 原件须 normal=true，且其完整 pin 已由 ROOT 确认。当前已知 job 为 1a295cea58c-d253-1254；完整正常 ROOT 接收凭据尚待绑定。

## 运行与资源

标准库整数与 Fraction 是本程序的数值语义。时钟和 resource 浮点值只控制限额与报告，不参与质量、概率或贡献运算。没有原神经 Torch/CPU 浮点环境的重演声明。

工作上限为 CPU 10 秒、wall 20 秒；发布期间 CPU soft/hard 12/13 秒、alarm 25 秒；RLIMIT_AS 与观测 RSS 上限均 512 MiB。任何一份数据/输出至多 4 MiB，INPUT 与源码各至多 64 KiB，两遍完整输入读取合计至多 16 MiB。完整源约 28 KiB；当前四个已知报告合计约 1.25 MB，尚须把 ROOT_NORMAL、INPUT、源及薄入口计入实际 provider 的 8 MiB 总输入和最多16文件限制。不能以外层资源上限替代 child 的真实限制。

这些是停止边界，不是已测运行时间。ROOT 可优先按当前已核 Colab private CPU45/wall60/每文件4MiB 合同运输，前提是最终全部 bytes/数量/入口和结果接收均满足原合同。不更改 profile，不重放旧 UNKNOWN 任务。

## 固定运算

全部3候选 ×3原law ×8训练context ×4模态=288位置。每个可用坐标固定73叶，计算两种期望、媒体项与分配项，再核恒等与 range×TV 上界。每位置4×73+1=293次计费乘法，最多84,384次。另按72个候选/context/law位置计算TV，各73叶。没有按负坐标筛选后才计算；负清单是完整计算的输出。

整条 law 不可用时保留其32个 None 位置，不只挑可用 context、不重新归一化。全部原 κ 与额外 baseline nonreg 门只核对，不加容差、不改变阈值。所有原 selected/thetaF 字段原样保留，不调用选角函数。完整三profile 的原报告仍绑定，但本诊断不新增任何 NDU 值或逆根。

## 输出与失败

唯一新目录为 <task root>/work/quality_transport_v1，须原先不存在。它与 profile 自己的 attestation 文件分离。正常只写 RESULT.json 和 MANIFEST.json，独占创建并全字回读。RESULT 保留288位置、72个TV位置、所有负/不可用/κ失败项、原选择、输入完整 pins 和实际计数。

可控制的异常保存 FAILURE.json，normal=false，并退出1；前置 INPUT 拒绝、硬终止或 carrier 出错可能来不及写完整失败文件，必须保留原进程回执，不能伪称正常诊断。只有 normal RESULT、正常 manifest 和外部正常终态均完整接收，才可引用新的实际贡献数值。任何失败都不改变原科学负结果或已有接收证据。

## 当前闭合与边界

源码、恒等式、固定菜单和已知四报告 pin 可静态审阅。完整 ROOT_NORMAL/终态原字节、最终具体 INPUT SHA、实际 carrier、唯一执行和结果接收尚未闭合。本诊断继承原独立 receiver 已证的实际 codec 与 law 语义；它不重新证明 VJP、Gram、代理方向、全局可行性或下一个候选。
