# ROOT 复核：ca42 V3 完整 Agentd 工程事件

固定产品源 ca42f670e3e2501363d22f952df578a314290b14 / tree 7ce64db75d0180d7a24c036e37cf5c96f3d30d17；本工程提交将是不同的新 push event。

## 源码与静态依据

ROOT 完整读取 387 行 helper、114 行 workflow、76 行协议和 41 行独立 peer；RUN 与 delta 逐字段检查。首次输出截断的 helper 后半已另读至末尾。
11+6+13 块替换按声明次数正逆重放，14 个生命周期/IO/JUnit 函数另作纯文本逐字比较；均一致。
ROOT 自己的两个正常 Git compare：base 856d→ca42 ahead16/233路径/28 Rust，fc46→ca42 ahead2/32路径/12 Rust；too_large 为 null，没有虚报成 false。
86 项输入共1333478 B：74项旧 tuple 不变且 compare 未触及、8更新、4新增；旧82项无删除。12项实际产品源沿 ROOT 已应用 ca42 的120项复核和24条普通Mac数据身份记录，不把本轮称为重读全部86个源码的完整语义审计。
23个必要测试由旧15个加新8个构成，whole-crate总数继续 null。整个 crate 无过滤；完整原重试日志须保留。
全部263项 ROOT 静态/数据核对通过；不是已编译或已运行工程测试。

## 独立数据身份

ROOT job 1a28b79eb85-774e-67fc 是普通Mac上已有15行stdlib字节核对器，只接收9个原文字段；223005 B输入，3591 B完整stdout，exit0/durable，全部 bytes/SHA256/Git 相同。
没有候选 AST/import、科学 kernel、模型、decoder、RNG 或工程命令执行；Mac没有被改作Linux科学环境。

## 真实门保持

固定整 workspace、同源 codex CLI构建/全字身份/--version、短独占TMPDIR、whole Agentd test→fix→fmt；job90min、step79min、命令共同4500s及finally90s均保持。
单项CLI1800/test1800/fix600/fmt120，三种线程参数仍1；没有物理内存/aggregate CPU硬界声明。
最终JUnit不得fail/error/skip，并须23个唯一必要叶；测试前后固定源必须一致。
fix/fmt后像仍需另审，postprocessed_content_tested=false；不能将原源测试结论套到后像。
旧 fc46 event be456d9cdef0b96e3eaf74186ad04a779a609183 / run50406283311，以及旧aeea/private/cache事件保持，未取消或rerun。
本次发布只启动这个新固定源事件；结果以实际run/原件另记，不预测成功。
