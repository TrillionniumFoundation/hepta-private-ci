# revision_02：固定四参数调用窗口
独审在未执行的原 Batch A 发现：旧 call-capsule decode_call_window 只允许 75 B / 11 条，而 f13 固定四参数窗口为 89 B / 13 条。原 A/B/C、旧 call-capsule 与其75/11上限全部保留。
唯一运行源码改动在 hia_affine_f13_binding.py：移除对旧窗口解码器的调用；函数内延迟导入已有、未改的 decode_f13，完整解码原 f13 body 后截取绝对 [29202,29291)；逐条核连续边界、固定89字节/13条、唯一E8的绝对目标，以及完整13条预期 Instruction。新增这两个精确窗口cap进入LIMITS；旧frame/decoder/IMUL/证据/证明/receipt语义不改。
其余7个核源码原字节复制到独立revision_02；路径来自新模块自身，旧源码不覆盖。此修订只消除确定的接口误拒，不扩大旧profile的任何许可。
这是一项静态发现，没有原f13实际失败H。新的有限资格与完整SOURCE_FREEZE尚待同目录最终封存；新请求将用明确v2唯一key，Root独占执行。
