# 仅新增 adapter 的一次有限资格协议 V1

## 授权边界与当前状态

当前仅准备源码/协议，尚未执行。Root 全文审阅本包后才可授权唯一一次 qualify_handle_actual_adapter.py。不得执行旧 V1/V2 资格、旧 ledger/codec/cleanup 测试、实际输入或 actual。即使某项失败也保留原输出；不自动修复后重跑整批。

一主 child，30/31 秒 CPU、60 秒 wall、512 MiB 地址空间、1 个 CPU affinity、nice 增量 15、单文件 8 MiB。两次小 CLI 各 5/6 秒 CPU、5 秒 wall；正常失败输出属于预期观测。复用原 cleanup helper（SHA68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2）的有限收取，不重测其旧 suite。嵌套终态不全时完整 child-tree CPU/RSS 必须 null，保留已收取观察。

## 八组控制

| 组 | 新边界 | 固定内容 |
| --- | --- | --- |
| 1 | 实际 profile / 容量 / 有界读 | 合法 metadata profile；pin、Arena State cap、归档来源三个变异拒绝；5 字节文件以 cap4 读取，拒绝且完整计入探测第 5 字节。 |
| 2 | 公共来源链 | 全合成 Context/old wire/资格 dictionaries；Context 域、seal 的 State SHA、旧通过数量三处变异拒绝。单元层只为合成 Context 临时替换期望摘要，不进入真实 CLI。 |
| 3 | 私有文档编排形状 | 两坐标、四个常数线的合成 JSON；错误 repeat、非空初态、错误 origin 三处拒绝。没有恢复数学 State。 |
| 4 | metadata-first | 合成文件的源 SHA 错配，以及 metadata callback 拒绝：均确认没有私有文件字节读取、私有 parse 或 Arena API。profile records 在 before/after 扫描后保持全值不变。 |
| 5 | 固定 12/13/10 编排 | 明确的 Python MockRuntime / MockArena；执行正常公开方法形状的固定流程，检查 12 apply、13 比较、10 export、3 个同父 duplicate / 9 个变化。5 个消息观察方法必须为 state_projection。 |
| 6 | 晚期 callback 失败 | 独立 mock 在第 5 个 apply 进入后失败；4 个 apply 完成、5 个尝试、caller-owned partial work=7 保留、close 一次；不得科学 completion。 |
| 7 | 末次多错误 | 在 metadata callback 中变更两个合成文件后失败；两个后置 SHA 错误同时保留，私有读取仍未开始。 |
| 8 | 正常隔离 CLI | 两次真实 python -I -B 调用：错误 freeze 在任何 Arena/私有读取前 exit1；同一已存在输出目录再次调用 exit1，原公共结果字节不变。 |

前 3 组合计计划 10 次直接 BindingError 观测；第 4/7 组合计 3 个合成 engine 失败；第 6 组 1 个 mock 晚期失败；第 8 组 2 个真实 CLI 预期失败。这是 8 个命名组中的有限子观测，不冒充 16 次新数学实验。

两个 mock 流程计划分别为 31 次成功 API 形状调用、15 次尝试/14 次完成；实际总数由记录求和，不能预填通过。所有这些都是测试替身，不是 46 次真实 Arena 或 ledger 调用。结束时明确确认 verified_handles、legacy_bindings 和数学 ledger 模块均未 import。

## 记录与通过门

test_handle_actual_adapter.py 每组先挂 attempt，再运行一次，finally 保存真实 CPU/wall；全组完成后写 ADAPTER_CONTROLS.json，失败组原样保留。完整 synthetic trace、两个 CLI 的终态和日志一并留存。主 qualifier 前后核对全部冻结源，分开记录上一次 12 项 wrapper 资格的历史来源与本次新资格；不把历史 passed 当本次完成数。

8/8、两个已知正常 exit1 CLI、源与 freeze 原字节不变、资源限制实测一致、0 实际私有 JSON、0 真实 Arena/模型/NPZ/优化/旧 suite，才可生成 passed operator。实际 freeze 还需 root 审阅记录，当前 prepared manifest 本身不能启动 actual。

本协议不新增旧 cleanup 故障扫描、不做 factorial 重放、不调预算、不读原 State 私有成员。测试文件与真实适配器在各自目录使用独占写入。

