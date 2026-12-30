# 受控中断与新进程原生恢复：根代理执行前审查

根代理完整审读 PROTOCOL.json、PROTOCOL_ZH.md、五份执行源，共同核对状态、原输入、文件字节和恢复分支。协议10,291 B、SHA acfd57183349dfa23a0ac24eb86a9bcf3071ff7fe75dd3ad1787b1136ef8e316；五源摘要已逐文件与协议再次匹配。还读了原v2协议，确认PATCH_TEMPLATE私有输入的完整spec与本次逐字相等。未运行任务模块、原生工具、模型或故障控制。

该测试的范围明确：原patch回应和完整9988 B工件/manifest先鉴定，记录实际artifact ID并同步文件及目录，原Rust正常EOF退出后，Python才按协议返回76。外层实际wait/reap并写盘，第二个全新Python/Rust仅从磁盘重读身份与原RPC，再执行一次restore。quality_status为null，策略为预声明中断即拒绝，HIA和模型调用均0。它不覆盖未知RPC、断电、生产active-pointer或任意crash。

入口用-I/-S、指定任务路径、0700目录、0600单链接文件和精确协议/源码摘要。输入总量120642 B，模板仅覆盖原A3的768项、3022个变化字节。协议保持原binary/config/policy；新source_path使新工件身份区别于已恢复的旧v2。完整正向和反向manifest、actual ID、source_path、parent ID及支持外字节均检查。

每阶段只允许一次指定mutation，回应尚未完整鉴定时持续保留未知效果状态，不再派发RPC或猜测恢复ID。finally只做所属进程清理和证据保存，不编辑权重；强制清理不能产生成功。原输入、binary/config、源码及候选完整身份均前后核验。任务锁只约束本harness；同config扫描是当时观察，不夸大为全局独占。

允许在正式peer确认同一冻结身份后，按原协议只派发一次：x230既有Linux通道、512MiB、1CPU、nice10、180秒，固定idempotency key。五项继承hard limit先验证；原FSIZE兼容方案为soft16/hard64MiB，既有parser约束保持。失败、未知结果、无JSON或超时一律保留，不扩资源、不修改源后自动重跑、不改变生产状态。实际执行和新峰值必须另有耐久终态与原回执；此审查不预告成功。
