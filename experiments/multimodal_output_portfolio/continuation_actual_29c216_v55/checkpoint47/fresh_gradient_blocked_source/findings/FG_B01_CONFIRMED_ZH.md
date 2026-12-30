# FG-B01：终末 JSON 类型闭包缺口

状态：已由完整源码链确认的必修项；89d4 未执行，本报告不是实际失败记录。原冻结源保持不变。

`ds_exposure.record` 返回的 `portfolio` 是四个 `Fraction` 的 tuple，`fixed_external_mu` 是两个 `Fraction` 的 tuple。`ds_endpoint.run` 将完整记录放入 typed retained endpoint；`ds_experiment.run` 又原样放入独立 RESULT。`ds_run.main` 最终经 `ds_io.Writer.json` 调用没有 `default` 的标准 `json.dumps`，该对象不是 JSON 支持类型。因此即使前序计算成功，结果写入仍会失败。这里没有运行科学函数来重复这个错误。

修补必须同时处理来源闭包。原 typed `ds.complete_dual_endpoint` 和对应 ACK 继续保留。只在独立 RESULT 内的 `dynamic_dual_endpoint.root_exposure` 字段采用精确、固定 schema 的可逆 Fraction/tuple 表示；saved reader 独立解码该字段，再与完整 typed endpoint 及原因果 ACK 比较。`ds.complete_loaded_result` 保存同一 JSON-safe RESULT，原 whole-result 比较继续存在。禁止通用 `default=str`、删除值、允许任意 tagged 对象或忽略 ACK。

待 runtime 同行汇总其余确定问题后，在独立 v1r1 目录作最小后继；数学/物理/VJP/目标/步长/资源帽均保持。所有新 actual 与 root flags 仍未填。完整八件来源原字及 SHA 在本目录 `originals/` 和 `FG_B01_CONFIRMED.json`。
