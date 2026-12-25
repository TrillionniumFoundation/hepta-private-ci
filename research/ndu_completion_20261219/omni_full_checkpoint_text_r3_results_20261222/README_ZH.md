# Omni 完整 checkpoint 文本尝试 R3：保存结果与明确失败

本轮唯一真实 Colab 作业失败，不能作为模型生成成功。固定科学发布为 `b4511893a509f9a40803ffd5d212185fcf17a087`，provider job `22ecdbf6-61ad-42cc-a5fa-bdec221dbd21` 实际 failed / exit 1；观察该终态的本地控制命令 exit 0，两者分开记录。

## 实际推进与首个错误

已顺序消费完整官方 Torch wheel **554,620,639 B**，其 SHA256 `3a78ea0a4d6605c1e351b33ab8aabe44ddb815239cec00cc6f85555d26c0a5a5` 实际通过；未写整 wheel 文件。这只闭合下载字节完整性。

随后 `torch_overlay.prepare` 拒绝 `original_package_has_no_unrecorded_sources`：实际 provider 三包文件名集合与官方 RECORD 的12,171个包成员不相同。拒绝发生在逐成员哈希和首次 Torch import 之前；原 R3 未记录 missing/extra 名称，因此目前不能确定具体缺失/额外项，也不能把差异归因于缓存或通过白名单跳过。

依赖安装子进程实际 wait 0，worker 实际 wait 1；两次独立 Owner 均最后 ECHILD、无额外收养子进程。provider 已保存 stopped=true、process-group-alive=false。

## 数值与费用范围

- provider 起止时间差为 **20.4893935 s**；原外层记录含归档为 **20.278365472 s**。这是两个不同观测窗口。
- 安装 Owner 窗口 **4.247804254 s**，worker Owner 窗口 **4.750786340 s**；不可相加替换完整 provider 费用。
- 保存 pre-ready frontend/neural 调用均为0，更新0，text records0；checkpoint loader / READY / 生成请求均未到达。
- 原 summary 的 `actual_backbone_forwards` 和 `actual_requests` 为 **null**，本投影原样保留，不改成实测计数0。
- 新源码和输入的外层前后、worker前后四份身份一致。全部105归档成员逐size/SHA复核通过。

## 原件与资源状态

完整归档 **1,877,588 B**，SHA256 `162892dfdfb6891a9daefd5a5d0188e856ebb42f0f938699eb1c0a0c6c2d0680`，105个成员合计 **12,855,924 B**。此小投影只保存摘要、原外部summary和完整成员身份表，不重复依赖源码与大原件。

原 release 命令实际 exit 2 / BOOTSTRAP_OPERATION_FAILED；之后一次成功 reconcile 仍记录 bound。后续官方只读 inventory 实际 exit 0，当前 assignments为空、占用数/速率为0；这不等价于原 provision 的 released 终态。原失败、历史bound和新观察全部保留。

已发布的只读文件清单诊断尚未在云端执行；因原endpoint不在当前权威列表，原“仅复用旧资源”计划未提交。后续独立元数据任务须有明确新资源合同，不重交本次R3科学，不将旧状态改写。

本报告仅读取保存结果；没有新增模型、ABI、训练或质量试验。三模态完整模型与四模态目标均未因本轮失败而闭合。
