# 批槽 Hildreth V2：ROOT 源码与输入核对

根因来自已保存 V1 全部16个 repair 的 solver_cpu_budget。V2在同一4CPU/8wall子窗及64扫内，将不同输出槽的分数和两行box操作批处理，保留每槽view顺序、共享lambda、box residual、NNQP helper及实际F32/目标字节/CE∧B验收。

ROOT已读模型新增292行和各处元数据、worker11处、parent16处、RUN2处以及完整方法/预算/请求。相对已全文审阅V1，完整6/11/16/2差分精确正向和反向同字；108行输入物化器仅10处新TASK前缀替换。math peer全文741行并核数学与新增接线；repo独立完成580/561/108行与资源全文审阅并报告无本范围阻断，正式peer原件另补。science尚未启动，无性能预填。

实际mkdir job 1a28e7df043-774e-8b6c、纯数据物化job 1a28e7e86d4-774e-8b70均succeeded/exit0。18输入333860B全部decode和SHA逐项核：10新文件、8已有同字，未覆盖旧原件；物化stdout2590B/stderr0。一次SSH读状态失败后同job重读取得终态，没有重跑物化。

V2批执行不是V1全局截止前缀或F64位级等价；新score words、已评分整波和逐槽计数分别核验。未在本提交宣称修复应用、四模态改善或预算内完成。V1完整490原件继续在上一目录，失败不覆盖。
