# Native226 / 同92坐标 BP：唯一 Q 资格结果与 T 前置绑定

## 已完成：Q 的实际数值资格

ROG durable job 1a29e826651-d253-b6c3 权威 succeeded / exit0，未取消、未超时。native 与 managed RESULT 均 PASS。实际 484 项检查、0 项失败；763 completed226 forward、1 original166 forward、3 个有效 VJP、240 reverse steps，61040 完成 forward steps，未以计划数字填补结果。

原始 Q 全部文件在 qualification-q-v1/。source8681、ELF2f3624、runtime09c10 与前后12个 source/input 文件一致。Q 的源码覆盖两个模型、92坐标、两个固定 h，及固定方向、gain-floor 单侧差分、逐位80步parity、完整计数与拒绝控制。它是在已曝光 fit position17 上、冻结参数/步长/容差下的资格；不是对全参数域、全部数据、libm浮点分支或真实数梯度的普遍证明。

保存检查行复核在 SAVED_Q_ROWS_REVIEW.json：388 条导数判定（coordinate 368、direction 4、floor 16），全部 same_declared_numerical_piece=true 且通过。这里只解析已经保存的字段，不新增 forward、VJP、FD 或训练。完整 EVENTS 311657 B，SHA 0db379c267ba196c6638a0b5cf47f7487cf2c2518e12e64dcff31396922dad99。

## 原始计量

native Instant 结果写入前 wall0.377778833s；managed child wall0.38486751494929194s，user CPU0.365769s、system CPU0.005996s。children peak RSS22952KiB，before_native同为22952KiB，所以这个历史峰值不能被写为已单独测得的 native 模型峰RSS。地址空间上限512MiB与MemoryMax512MiB仍分别记录。输出约319219B是 managed RESULT 写入前的值；最终完整文件按manifest实际大小计。

本事件只做资格 Q，0次训练 T；并非编辑/BP训练时间比较。原第一编译失败、第二编译成功和 Q 成本分别保留，不把其中一个成本替代端到端成本。

## V1/V2 运行器与镜像记录

V1 的既有RUN错误路径会尝试写LAUNCHER_ERROR；root静审发现后，在首次Q前只用run_created_here四处guard修正，V1未执行/原字保留。Q实际运行资格是52fc64e1…的V2，资格目录此前不存在。V2完整原字、patch和请求在qualification-plan-v2/。

V2 main镜像任务的工具响应曾MCP timeout，原响应附H_Q_AUTHORITY_RAW.json；未重发该事件、未把它当作科学失败或成功。ROG原件已被root核对，唯一Q请求reused=false。本包是另一个独立证据目录，不覆盖上述未知回执的镜像目录。

## T：真实 Q 绑定完成，尚未执行

training-plan-v1/TRAIN_EXPOSED_ONCE_V1.py 为仅准备的独立 runner。实际二进制不重编，源/input不变。启动前后要求：
- Q managed RESULT exact SHA09be1922b28300f21c53e9755444eb06232b54618089ebf9cf9278ab3922b1a4；
- native RESULT exact SHAed36f903f5cbfb815f84e812712c25e1f61e2e5b0d902766111f7acecc1179e6；
- 实际Q V2 launcher exact SHA52fc64e15299051c90cc4af386c4db5dd3f396c248fd8282ad2ce6136abaf3f0；
- Q所有保存文件原字、763/1/3/240成功计数，以及与当前source/ELF/runtime完整相同的身份。

T 只运行已经冻结的 train-exposed：同32原顺序样本、同134冻结/92可训练参数、同gain floor，24步full-batch projected SGD，lr=.01。无调参、line-search、选择最好checkpoint、新目标或新确认输入；endpoint固定24。原科学程序保存25模型/24梯度/全部逐例和endpoint输出。成功工作量门为800 forward、768 VJP、61440 reverse steps；COMPLETE只表示实际完整执行，不表示改善。

T runner 仅将mode/独立目录/计数与先前冻结T资源合同接入：1CPU、nice19、AS512MiB、MemoryMax512MiB、CPU120s/wall180s，科学单文件4MiB/总量32MiB。新目录training-t-v1且具run_created_here保护；不覆盖Q或历史目录，无自动重试。完整Q_TO_T_RUNNER.patch供审。准备只AST解析，尚无T durable launch。

## 科学解释边界

P15 target仍是标签CE解析输出梯度、固定读出逆问题与内部collocation目标；本轮不能改称外部agent轨迹模仿或全链BP-free。编辑臂优化内部drive SSE，T优化完整动态CE；相同profile/92维支持不把两个目标变为相同。当前官方train/test历史曝光边界不变，原32样本是训练诊断，不是新确认集。
