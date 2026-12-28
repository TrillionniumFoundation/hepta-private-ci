# JointStep 独立因果消费者（source-only）

入口 source/verify_saved.py；新检查 source/gain_saved_causal.py。请先读 PROTOCOL_ZH.md、MINIMAL_READER.patch 和 RESOURCE_SCOPE_ZH.md。

生产者 MF 9159d14f 原封不动。一次继承的全档/全 typed 读回中，额外验证 2 readout PB 返回与两中心行 reverse/forward/probe seed、output/raw/state cotangent 的完整原字因果对应。没有重算数学。

根按独立 MF/source-only 请求先物化，再在真实生产者原件全部完整时填写输入并启动一次300秒只读验收。未来原件 pins 保持 null；本包没有实际 reader 结果。正式运行模板在 templates，根的 source SHA/ZIP 身份已填版本见包外 *.request.json。原模型、目标、native、FD、H调用均为0。
