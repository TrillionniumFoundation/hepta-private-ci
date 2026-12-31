# HCSN 共同快照缓存：新增资格协议 V2

当前只准备源码，未运行新资格。基线 hcsn_async_cells_v1 的字节不变，不运行旧8组或原图。主线程全文审阅后才能明确批准一次本入口。

## 单次入口

```text
python -I -B qualify_cache_stub.py --freeze <same-dir>/SOURCE_FREEZE_V2.json --freeze-sha256 <frozen-sha256> --out <new-directory>
```

一个child运行 test_cache_qualification.py：单CPU、512MiB、CPU30/31秒、wall60秒、单文件8MiB；原cleanup不变，finally最多5秒；收集工件与receipt合计24MiB，失败读取和探测字节也计费。来源扫描读取固定原件的字节，属于真实I/O。

## 六组新增语义

| 名称 | 有限范围 |
|---|---|
| shared_input_and_immutable_payload | 同输入/身份两次、不同purpose，仅一次求值；原caller list后来改动不影响已接受tuple |
| distinct_exact_input_context_graph_arithmetic_precision | 一个不同点、不同context/graph/arithmetic/precision，共6个不同键，不得错误命中 |
| failed_miss_no_cache_no_retry | 四个独立cache分别缺观察、反序、非Fraction和BaseException；每个失败后0条目，再次入口拒绝且无第二次求值 |
| capacity_28_no_eviction | 28点填满；第29点在求值前拒绝，原条目和字节数不变，第一条仍命中；拒绝后查看仅属合成状态验证 |
| serial_single_producer_gate | oracle中重入被拒绝，外层miss失败不入cache，后续禁止重试 |
| one_coalesced_7D_trajectory_and_request_binding | 一条新7D仿射stub轨迹；独立逐块有理数参考核history、旧恒等项和存储值；每个逻辑请求重新绑定reply序号/purpose与完整七观察；纯整数版本集合核19+10−1=28 |

共9个cache实例、1次新core.run，逻辑cache入口尝试合计≤190、底层小stub callback≤68。以实际记录为准，不填上限。提前收敛按真实前缀报告，不按141/28填写实测。

不重跑旧端点/小数/journal八组，不导入mpmath、NumPy或金融图，不读TRUTHS/NPZ。基线既有资格不是这六组的新执行。

## 准入和失败

必须6/6、固定case、9实例、1core轨迹、上述两项调用上限、旧suite0、真实图/Hessian/solver/actual/cloud均0且mpmath未导入。CACHE_CONTROLS.json与CACHE_OPERATOR_RECEIPT.json绑定freeze、终态、CPU/wall/RSS；两个child日志也保留。

源不一致、非零退出、未知终态、超时或任一检查失败均不准入actual。保留首次失败工件，不覆盖、不自动改预算或重跑。未知完整CPU/RSS为null，不能从计划推断完成。

