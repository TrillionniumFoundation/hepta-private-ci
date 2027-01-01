# 同进程父模型配对与有余量 rank-one 构造：Native176 执行准入

本次准入新的、一次性的 176 次前向实验。原 Native88 V5 已完成但科学门失败；其完整记录和阈值保持。这里发布新的方法、证明条件、代码和固定运行入口，实际效果须由本次原始输出判定。

## 科学问题和改变

V5 中三个目标的实际 margin 略低于 1，且新运行与历史捕获的 hidden/未编辑 logits 存在逐位差异。新设计先在同一进程、同一模型取得十二个父 anchor，再一次构造和冻结十二份 target-only rank-one 补丁。之后分别评价十二个 teacher、六十四个保护输入和最多十二对递归前缀。上限为 176 次模型前向、2,272 个输入位置；递归输出包括停止 token。

新补丁使用精确有理数和一次 binary32 ties-to-even 存储舍入。构造的 1/64 余量是事先固定的设计参数，不是无条件的硬件误差界。理论中的点积误差界依赖规定的算术、有限值、非下溢及溢出裕量条件；实际 Torch 点积图不能仅由软件版本推出。因此最终仍检查真实 logits margin≥1、每个配对的 hidden 和全部未改 logits，以及递归输出。

候选只通过当前 hidden 查询既定十二个 Q16 Cell，不以输入标签、目标 token 或样本编号选择补丁。原几何、原目标、保护阈值 1/5000 和保护 argmax 门不变。只改每个 Cell 的目标行，另外两条可编辑行保持父字节。完整词表仍执行 50,304×128 头部，局部补丁大小不等于整个模型或完整 head 的计算量。

## 配对门和历史门分别留存

八个同进程配对门覆盖 teacher margin、Cell、父/候选 hidden、全部未编辑 logits、六十四例父路由、保护完整词表逐位相等、数值误差及 argmax、四条递归 EOS。历史捕获身份另有独立门；`combined_gates_passed` 同时要求二者。`scientific_gates_passed` 兼容字段明确等于 combined，不能把正常 exit 0 或 matched 成功写成历史也通过。

六十四例已经用于开发，不能充作未见分布的新鲜泛化样本。保存的 hidden 差异辅助量不作为 token KL；只有完整 logits 分支的相应界用于 token 分布。七次完整 76 字段检查核实模型状态；物理恢复写回的是完整 head，其他字段靠前后身份检查确认，不宣称对任何任意副作用都能强制回滚。

## 源码与独立审阅

科学来源树为 `19503faf403736809d2a2b9a83fc30f009ea7a73`，含说明完整树为 `a90f33e6469fdc5cfcc447db77ac108a3b6ee15e`。二十个科学源的 freeze SHA256 为 `30ce92db90b202415855f09d7a880a752b9e7ca6cd7af8998cccb986a88a6047`。

Actions 准备树为 `ac44882916b3e68c16289b474df84710a7aac393`。二十九个 source 文件中二十八个由 freeze 绑定，freeze SHA256 为 `75425d6429d3a03bd944bcfb59df8470b066f838903e50c042fb3e8a54a23f1c`。科学源与上面二十件逐字一致；六件供应实现与成功 V5 相同。Root 核对两树共六十六个本地原件的完整 Git blob 身份，全部吻合；不执行产品代码。

Root 已阅读全文中的新构造、指标、driver、outer、router、输入路径、setup、理论和协议，并审阅 Actions 的精确修改、workflow、admission 与两份独立静态结论。独立审阅未发现必须先修复的科学或运输源码问题。没有为本次准入重复运行模型、数值构造、供应控制或旧实验。

唯一说明文字修正是 UNKNOWN 终态的归档范围：`finally` 会尝试归档，但主 artifact seal 拒绝 UNKNOWN。只有正常已知终态和实际成功上传后，才能说完整 raw 已保全；UNKNOWN 时仅保留能取得的失败/delivery 回执。本修正不改冻结执行源码。原准备协议、admission、清单均独立保留。

## 一次运行与资源

固定五十二个供应对象共 335,617,260 B，原三十九个 wheel 和精确软件门保持。六个供应阶段后仅派一次新的科学 outer，其下一个科学 child。科学窗口 600 秒；child CPU 450/460 秒、wall 480 秒、AS 8 GiB、一核，outer 与清理按原合同另有固定截止。科学目录 48 MiB、原始科学 ZIP 52 MiB、主 artifact 64 MiB；失败下载前缀沿原路径另有 200 MiB 上限，不能混称总运输仅 64 MiB。

公开 research 分支、fresh parent、首次 admission 路径和 run_attempt=1 共同限定本次触发；无定时任务或自动重试。Root 独占 ref 写入，使用 expected-head 比较及非 force 更新。HeptaRuntime 的 Colab 提交前所有权拒绝与 Kaggle 未就绪记录保持，当前用已成功供应的 Actions 作为本实验备用执行入口。

本次同时留存 Runtime Provider 八组合成接口控制的实际成功记录。该记录有 1,023 项独立保存数据核对、四次 synthetic body 和一次 InterfaceDouble，真实模型前向为零；它解决有限接口控制，不替代真实 checkpoint、生产 lease、跨主机发布或模型收益验收。

实际实验结束后应继续据输出推进：构造或科学门失败须保留原件并修复具体问题；若同进程成功而历史漂移，分别报告两类结论。源码准入本身不关闭原始权重唯一反演、真实分布外泛化、多运营商效率或全系统生产采纳问题。
