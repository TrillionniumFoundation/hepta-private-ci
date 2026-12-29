# HIA 同次 forward 节点与 pullback：实际运行

固定运行 `rog/1a2c20f09cd-49c7-16983` 已成功退出，stdout/stderr 完整且持久化。260 项集成检查和 27 项 mock 合约检查全部通过；后者本身没有进入 ELF、模型或根求解。

实际完成 8 次 forward、8 次 backward、18 次 Newton 更新、149 次原生调用：residual/slope/division 各 26 次，scale7 71 次。加载 5 个已保存 ELF，没有重新编译、回放旧菜单、重试或 fallback。

同一 forward 所有权、父节点种子累积、输入/保存量绑定及错误传播均按固定菜单验证。结构工作计数为 27,864,432，其中节点 27,826,544、独立参考 37,888；该计数不是全部 CPU 指令数。

源码 24 件、父运行时 31 件、预检 129 件、镜像 5 件、辅助 4 件以及实际加载运行库 18 件的文件身份前后相同。进程内存映射因实际加载而变化，两份原始 maps 均保留；不要求或声称 maps 文本相同。

该实现仍由 host 计算 moments、超越函数及根控制，并用 HIA ELF 完成所列叶算子。旧可选 Torch adapter 本次未执行；真正的 Torch 接入由另一个独立后继实现和实际菜单验证。这里不报告神经模型训练、全原生 NDU、整体性能优势或生产安全结论。

`RESULT.original.json`、bootstrap、contracts、根审阅、接受记录、绑定请求和 H 状态/日志均保留原件。结果对象还列明未在本轮全部下载的远端 journal/attempt/rows 文件及其字节和摘要；完整归档下载另行推进。
