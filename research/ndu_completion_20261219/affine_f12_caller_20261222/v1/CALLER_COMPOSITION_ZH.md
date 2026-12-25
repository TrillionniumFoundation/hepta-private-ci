# 完整 f12 调用者组合：首批 SOURCE ONLY
原 image 35,798 B 不变；本批固定 f12 [23309,26802) 全 3,493 B、17 block、46 op、105 个首次文本出现顺序的 SSA 名和 2272 B frame。四个外部 u64 参数占 private argument table 64 B，公共 result 为 8 B。
## 全部四个 CALL 与局部 CFG
局部 E8 PC=106、495、2052、2410，目标 f10、f10、f11、f11；同一具体路径至多三次调用。四窗口 typed source 名、实际 live 槽、MOV/LEA/E8/返回槽逐项绑定，完整字节与 SHA 在 CALLSITES.json。
binder 按 block/out 唯一查找，不依赖 JSON block 排序；首次文本名字顺序决定实际槽。复用旧 call binder 的固定 marshalling 来源和 layout 门，原七个 R2 源和已封 call 源不修改。
新 decoder 只在原整数语法增加四个固定 E8，完整解码全部字节、分支边界和目标，要求本体 CFG 为 DAG。CALL 正常后继为 next PC；abort 后继由后续摘要模型加入。本批尚无机器执行器或可派发入口。
源 CFG 也必须为 DAG，17 block 结构可达；结构可达不表示各路径对某个具体输入可行。
## 条件化摘要与组合定理
Theory 为 f10/f11 各建共享纯函数 A_f(args):Bool、V_f(args):u64。Core 与未来机器 caller 使用相同函数，但各自从源变量/实际机器槽获得参数；不预先假设两边参数相同。
源 call 的 abort path 为 path∧A_f，正常 guard 为 path∧¬A_f 并取得 V_f；公共八字节只到 f12 自己 return 才写。callee 的 private frame/result scratch 不属于外部结果。
必要前提是实际 callee 对同一参数具有这些返回/中止关系并遵守 private ABI/frame/register 合同。若未来 caller 违例对任意 A_f/V_f 都 UNSAT，才能把已证具体 callee 关系代入；当前没有新 solver 结果。
f11 同 image 的实际叶子证据已存在；Root 刚报告 f10 H0，但完整 23 件仍在核收。本批不伪造尚未收到的 f10 proof pin，不把旧三窗口资格推广成当前完整 caller 通过。
## 可观察字节、栈与资源
parent live 槽、16-byte-per-argument scratch、8-byte result scratch 分离；CALL push 占独立八字节。child-private 可任意变化，不能当成保持原值；后续完整机器检查须证明 caller 不读取其范围且 callee 不改其他 caller 字节。
组合栈显式保守 8192 B，容纳 parent 2272 B、CALL/saved-frame 与 child 至多 4096 B；不改变旧 R2 单函数 4096 B 合同。完整 text 不可变、与可写 caller/child stack 和 external result 分离；合法初始化、外部区域分离、无并发/异步故障仍是 loader/caller 前提。
未来机器摘要须核实际 RDI/RSI、push/返回 continuation、callee-saved、volatile clobber、abort 后不继续、完整本体内存访问。文件 SHA 不能证明实际映射满足这些前提。
上限固定在 binding.LIMITS：Core 1024 processed blocks/8192 ops；机器512 paths/65536 instructions；1024 summary applications；768 decoded instructions；word64/byte8。前缀实际计数和错误不得由预算代替。
新范围仅完整 f12 的条件组合准备；硬件 ISA、整个 affine 三缓冲区、公共 lowering_refinement 和生产准入仍未证明。当前 0 import/AST/SMT/Native/编译/模型/H，Root 唯一派发，下一批继续机器摘要与有限入口。
