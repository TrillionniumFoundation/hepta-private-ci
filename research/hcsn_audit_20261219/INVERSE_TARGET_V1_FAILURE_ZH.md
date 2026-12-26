# 标签逆目标编辑 v1：本轮执行失败与最小修复依据

2026-12-19。本轮从远端基线
`d6bb277d16ff65ca9af6e193a53b8b6387b49552` 原样执行冻结十五 case。
执行前本地没有该模块 results；这不排除其他会话或主机曾独立执行。

## 结果与原始记录

- 15 个 case 全部进入执行；6 个结构性负例按预期拒绝并完整结束。
- 9 个正例在第一个接受更新之后，均发生 JSON 持久化异常，尚未完成八步学习。
- 根摘要的 `scientific_gate_passed` 为 `false`，不能把 Python 正常退出当作科学通过。
- 外部进程总时 `9.943496911000693` 秒；入口至最后科学保存 `9.857378702999995` 秒。
- 204 个候选、195 个拒绝、9 个接受；9,226 次物理逆调用全部返回，其中 15 次随后被物理盒拒绝。
- 源身份在执行前后相同，没有修改标签、步长、容差或再运行科学面板。

原始结果本地保留在
`../hcsn_continuation_20261218/inverse_target_learning/results/run_v1/`，远端以
[inverse_target_run_v1.tar.gz](inverse_target_run_v1.tar.gz) 保存全部原字节，
解包位置与身份见 [AUDIT_EVIDENCE_ZH.md](AUDIT_EVIDENCE_ZH.md)。
根摘要为该目录 `summary.json`，完整费用为 `completion_receipt.json`；
逐 case 的 `summary.json`、`arrays.npz` 均保留。外部调用及输出见
本目录 `inverse_target_execution.json`。

9 个正例的 case JSON 停留在上一次成功保存，而 NPZ 已前进至接受候选；
这是一项真实的跨文件不完整状态。根摘要分别保存最终 JSON 与 NPZ 哈希，
并记录 `error`、`persistence_error`。不得将正例的过期 JSON 与新 NPZ
视为完整配对，也不得把它们伪装为已经完成的学习结果。

## 异常机制

错误为 `TypeError: Object of type bool is not JSON serializable`。
`editor.py` 中 CE 门的 `guard` 由 `np.finfo(float).eps` 产生 NumPy scalar，
所以 `decrease > guard` 是 `numpy.bool_`。该值进入 `candidate['gates']`，
标准 `json.dumps(..., allow_nan=False)` 无法序列化。负例在进入 forward
接受门之前拒绝，因此没有触发此异常。

独立的类型边界检查复现了同一异常：
`type(64*np.finfo(float).eps).__module__ == 'numpy'`，其比较结果也是
NumPy 类型；转换为 Python `bool` 后 JSON 正常保存。
这个检查不生成新训练数据、不调用物理逆、不进行第二次科学运行。

最小修复是仅将该门写成 `bool(decrease > guard)`。其真假值与比较条件不变；
不应通过 JSON 通用字符串回退掩盖其他未支持的科研数据类型。
修复后的源、manifest 和协议须作为 v2 发布，v1 协议、manifest 与失败产物保持原样。

## 身份

| 项目 | SHA-256 |
| --- | --- |
| v1 protocol | `d5c880c66e5ec4196b7e8e22121d03a543abb8ae749fb94dab83e1acb90f5022` |
| v1 source manifest | `10aa71640066aa0a20bd5f38e97323291438bebb6c10e703722b5325a6c6f566` |
| parent physical inverse | `b5ce7066cf3be100c10d2d050a643298569c64a4c24851accab1ba878642c3e5` |

此前一次 shell 启动尝试因 `/usr/bin/time` 不存在而退出；Python 未启动、
科学模块未执行、结果目录未创建。随后改用标准库测量子进程，实际科学运行次数为一。
