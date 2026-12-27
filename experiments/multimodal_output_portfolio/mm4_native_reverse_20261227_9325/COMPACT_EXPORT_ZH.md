# 可携带的 MM4 原始导出与只读复算

review_export_v1.zip 是由已完整独立读回的 937,107,177 字节原始归档选取的 32 成员导出。导出保留 197 个 typed 数组、完整返回梯度、全部四类冻结方向、17 个标量点值及 146 对 native 原始请求/返回；不冒称此小包等同于完整原始 archive。原 archive 身份、独立完整读回及本导出的 manifest 分开保留。

根执行器在不调用模型、native、codec 或目标源的情况下验证全部 31 个 manifest 成员、197 数组的原始字节 SHA、890,994 数组元素、四类 AD 内积、17 个点值、8 个既有 FD、146 对 native 协议记录。四类内积与保存结果逐字相等；FD 使用原始固定容差，没有因复算改变容差。完整结果见 COMPACT_EXPORT_READBACK_V2.json。

运行：`OPENBLAS_NUM_THREADS=1 python3 read_compact_export_v2.py review_export_v1.zip --output new_readback.json`。NumPy 必须可用；输出采用独占创建，避免覆写已有结果。

第一次只读 reader 把 request digest 错当成包括换行的整行 SHA，在 wire 检查处退出 1；它未写出成功结果，也未触发科学调用。原 read_compact_export.py 和 COMPACT_EXPORT_READBACK_V1_FAILURE.json 保留。v2 按原完整 reader 的 wire 合同修复：请求摘要排除唯一末尾换行，返回摘要包含换行；同时核对 command/sequence、响应绑定和 DENY_ALL。不是重跑科学实验。

本阶段是 target-free reverse qualification。此前存在 8 次既有公开输入的 codec decode；没有新输出 compose/目标评分。范围更正见 SCOPE_CORRECTION_ZH.md。费用记录 hardware_time_calibrated=false：0.0005 等固定费用是实验效用单位，不能视为已经校准的延迟、能耗或货币成本。
