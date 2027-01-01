# 真实 context_ndu 训练：最终环境绑定窄审

## 结论与范围

在本次实际读取的精确版本中，未发现新增确定阻断。新 BIND_READY.py 全文、原/新两处差分、完整未改 launcher 已读；模板通过原字重构证明仅三处替换。纯 saved-data 检查首次 68 项通过，未导入或执行 binder、launcher、候选、Torch，没有 H 调用或训练 dispatch。

最终 15 成员绑定包 Git `bc37d5724c334010aef5667b741eb85cd118d708`，631,711 B / `735e35ee22f448fa815ded2176c5faf25232915fe174999932e79b96cfba3273`，已全文 fetch、核全部 15 成员 pins；其中十件关键原件与本地本次检查输入 pins 再逐项相等。本包内嵌其完整原字，附本次保存数据检查源码、完整检查报告与原工具返回。

本窄审承接此前完整 transport 审查 `34d163e1798bf71ec29827db69b3c4a55e77045e`，不重复宣称全量复审 42 源文件。Root 保持最终正常请求准入和唯一实际派发的责任。

## 已逐字核对的最小变更

模板原 140,074 字节，经且仅经三处唯一原字替换生成新 140,090 字节：

1. 恢复 job 由 `1a2d34e1e01-5600-2638` 改为原续传 job `1a2d36487e0-5600-282a`。
2. RESULT 路径由原根 RESULT.json 改为同原根的 continuation_v2/RESULT.json。
3. 恢复源包由 `85f42a1a077c274f9fa885e88442f32500c00018` 改为 `45340f07934341178fca4d384057d7bd68813fed`。

BINDER 只有 TEMPLATE_PIN 和 RESTORE_JOB 两处替换；完整新源码 5,909 B / `6add4e4a8ffa267e77deef110d23aa5b661693ab0fcf34cf87aff7629ac97247`。未改 H0/双 EOF/RESULT 条件、原子私有输出方式或正常请求构造。Launcher 保持原字 5,641 B / `62308bd05c3bdb76e6cae4ee057e0bc9163806d217f0d354e4262782656681cb`；原 v1 私有 venv 路径未变。全部内嵌 science/transport、输入、菜单与资源字段随模板原字等式保持不变。

## 原实际接合

原 continuation job `1a2d36487e0-5600-282a` 的原 START 与 H0/durable/confirmed 终态接合；完整原 stdout 25,472 字节、stderr 0 字节按页偏移/hex/text/EOF 与落盘原字相等。RESULT 25,348 B / `5b457b9a04baa311393a3e59f037e0469a9d3b74bfa226435f638d8e95c0a872` 与最终 stdout 的 result_pin 及剔除该 pin 的对象严格相等。

保存的环境原件显示首错/次错为空、model_calls 与 tensor_loads 均为零，实际 Python 3.12.3、Torch 2.9.1+cpu。另存 h_file_info 的 copied Python 是 8,020,928 B / `e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f`，link_count 1、mode 0755、uid/gid 1000；version 五字段使用 Python 精确整数解析，包括纳秒值。此为保存的原采样，未进行新的活机读取。

已从模板独立构造唯一 result-pin 字段替换，完整序列化等于 REQUEST.packet.json：140,177 B / `c64fa51cdb39ceb89b03cd0b5edb43be7918a635d69e0c71f838220bbd8160ff`。再按已审 binder 的实际固定 host、private Python、六项 argv、cwd、六项环境变量、stdin 和 H 资源构造整个请求，完整编码逐字等于 H_REQUEST.NORMAL.json：147,408 B / `77df68444d1db25bab37e2a5110903bb2f6616203c9898557d7ebc91c2b6e7ef`。正常 key 固定为 `ndu-r399-context-ndu-one-update-retained-282018-v1`，H600、CPU100%、2GiB、nice15 均未改。

## 接受边界

这不是训练实际成功证明。binding receipt 的 BOUND_NOT_EXECUTED 和零 dispatch 是该次绑定的保存状态；本审查不推断以后是否已发生 dispatch。没有重放原下载失败、续传、恢复或其他科学任务。

实际启动时原 launcher 仍须核私有 interpreter 与 predecessor RESULT 原字、任务祖先守卫和空间门，之后才 exec 原 transport。保存的环境 H0 不替代训练 H0、真实 child 终态、完整双流、RESULT 和实际 witness/私有输出回收。此前 transport 审查的失败前缀与日志截取边界继续保留，不把任何成功字段单独当成完整科学证据。
