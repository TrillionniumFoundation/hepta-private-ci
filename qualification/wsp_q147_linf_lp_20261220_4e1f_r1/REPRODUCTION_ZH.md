# 输入恢复与复现边界

实际执行源码由 SOURCE_FREEZE.json 逐字绑定，协议为 PROTOCOL.json。公开目录不提供原模型、标签、转移、目标具体路径或原私有 Actor／求值器源码；SOURCE_FREEZE 的完整执行范围因此大于 Git 白名单。

## 已保存的科学输入

137 个输入共 14,403,511 字节，逐项身份见 INPUT_MANIFEST.json。它们均来自既有私有四事件包：`Hepta_NDU_Opportunity_Q147_Construction_Bounds_20261220_R1_Private_Evidence.zip`，21,245,248 字节，SHA-256 `577971aaaf086283d252248b262ce5e4a70961241637373f159ba44523b4bec1`。该 ZIP 又作为原字节组件保存在综合 R1 证据包内。

| 参数根 | 四事件 ZIP 中的根 |
| --- | --- |
| r3-root | inputs/r3 |
| diagnostic-root | events/01_reference_advantage |
| screen-root | events/02_target_screen |

把 INPUT_MANIFEST 的相对 path 拼到对应恢复根，逐项核 bytes 与 SHA-256。私有 INPUT_RECOVERY_MAP 保存本次实际恢复路径和逐文件核验；不应仅凭文件名或绝对路径推定身份。

新增 runtime 依赖在 RUNTIME_BINDINGS.json 中：五个实际 SciPy／HiGHS 实现文件，共 6,465,733 字节，完整字节保存在准备包 private/runtime。它不是完整 Python／操作系统镜像。执行必须满足冻结 NumPy／BLAS／SciPy 身份与 CPU 0 可用条件；六个数值线程变量固定为 1，不通过修改版本字符串规避检查。

## 准备包与唯一运行

准备包 `Hepta_Q147_Linf_LP_20261220_R1_Private_Preparation.zip` 含实际完整源码、协议、runtime、恢复映射及重连记录，共 2,512,739 字节，SHA-256 `d444892ba28d7892bbef254e4d87ebe9ee52775ab6d9c543247f705b9f4e8e11`。其真实 Library 保存回执在科学启动前生成。运行器在写 RUN_STARTED 前核回执成功、准备 ZIP 哈希及协议／源码身份。

```text
python [event]/public/run_linf_lp.py
  --r3-root [four-events]/inputs/r3
  --diagnostic-root [four-events]/events/01_reference_advantage
  --screen-root [four-events]/events/02_target_screen
  --preparation-receipt [event]/private/PREPARATION_SAVE.private.json
  --preparation-archive [preparation.zip]
  --protocol-sha 1342fe634298082b23d46eee1d3bd0d9037b9c44d7377854db4444065309210e
  --source-freeze-sha 5a4f7ecac454f3773f8f84ddc48943274ba5e46cbf42e5a253f4faa10fdc5934
```

方括号需要授权用户绑定真实路径。绝对路径无需相同，文件字节必须相同。已执行事件采用 create-only 文件，不能在原目录重新调用来覆盖历史；独立复现必须建立新事件并报告新执行身份与成本。

旧临时 home 准备目录曾在环境重连中丢失，当时 LP／Actor 均为零。当前实际实现重新取得并生成新身份，原丢失 manifest 不伪造恢复。先前科学输入由成功保存的旧包恢复。源码、协议冻结后补写的解释文档不列为事前预注册材料；这是已曝光目标上的新算法，不是盲试。
