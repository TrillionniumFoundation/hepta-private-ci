# Q4 gamma=1 duration/compute：独立本地双进程

本包是新目标的最小 local owner；不发 H/Colab/Git 请求，不改项目权重。它原字嵌入数学包 f030585868aaffff9d581d52a052c89fe566fc037c8955cf746ad428bf6f8512 和两个固定输入。数学包含完整13点、16表、13组矩/余切方向、12候选、16完整负例及新时间/计算费分解；旧gamma=.8值、导数、排名均不作新结果。

唯一入口是 `RUN_LOCAL.py --out ... --source-sha ... --source-zip ... --review ... --review-sha ...`。ROOT_PLAN.template 和 NORMAL.template 在并列 delivery，由 root 全文审阅后填真实批准及 SHA。输出固定在 Library restored/q4_duration_compute_local_v1/actual_v1，必须不存在。source/archive/review/输出的完整来源及隔离在任何 mkdir/emit 之前验证。

owner 写完整源/输入/实际 argv 后，启动一个新 producer 子进程；机械核全部退出、完整 stdout/stderr/EOF、所有原字与 source/input before/after 后，才按根预批固定规则启动另一个 saved reader 子进程。它没有在两个进程之间假装另一次人工批准。

producer 是13个真正新 graph；reader 没有 builder/producer/root constructor 导入。reader 完成全部正关系和全部16预登记 code/path负例之后才写参考参数状态。无严格新目标增益则 HOLD，旧目标的获选theta不自动成为新获选theta。

actual/root admission 全部空。完成运行仍要求 root 把真实外部 exec/poll/stdout/stderr 与最后 receipt 逐字连接；本地身份不冒作 H/云资格。参考时钟/compute单位不是实测CPU/FLOPs。

本载体源从已实际闭合60d6ca01 fresh local owner派生，完整父字节与准确差分在delivery；保留同一绝对close状态、create-only、不可退款写入和全部失败前缀。producer/reader时限各自独立；详见 RESOURCE_CONTRACT_ZH.md。
