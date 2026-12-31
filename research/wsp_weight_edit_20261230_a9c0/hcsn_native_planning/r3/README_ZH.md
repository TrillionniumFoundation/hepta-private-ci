# R3 输入域核查

本目录从已保存公开核查ZIP逐字恢复。实际HIA与Core的A/B输入界均为±Q；8Q用于中间值。
对同一DAD使用A_scale=1有151个packed输入超界。状态3是源代码推定的拒绝码，实际native返回为null。
本阶段reference/native/fit/copy/forward/TEST读取均为0；恢复阶段也未执行这些操作。
audit_input_domain.py、Core gate片段和RESULT_R3.public.json保留原摘要；R4在独立协议中采用合法的精细输入归一化。
