# 原第二轮的正式退役回执

本次正常工具回执确认原 job 1a297693a1a-d253-2b53 已进入 retired_unobserved。原 request digest 为 c0062359223ec9d3ac9017101b1e7ae3c757fe1b94abcb9757ad1c8b80d6b769；官方工具记录 future_original_launch_fenced=true、retirement_publication_confirmed=true 与 audit_recorded=true。fence 为820字节，SHA256 7452e40bd99bca09a268b62f6b6a4b0ba5457af7001132618a150e24dc136187。

这关闭的是原身份后续启动的管理对账。历史执行结果仍为 unknown；current_process_quiescence_verified=false，business_effects_reverted=false，original_request_must_not_be_replayed=true。不能从退役推断从未运行、已经撤销业务效果或原科学质量门已通过。当前没有第二轮正常科学终态、结果档案或独立接收。

前两次 retirement_unknown 与原 launch_unknown 均保留；前一只读 probe 在观察时未见 actual_one/原 job 目录，也不能改写历史。此次正常回执由原官方工具在同一原身份下产生；没有手工创建原 job 目录、launch lock 或 fence，没有以新 key 重放原科学请求。

回执 schema 实际为 hepta.process-retire-unobserved-result.v1。当前 Git main 的另一个 v2 接收约定不用于倒推实际部署身份；本记录保存实际返回原文，不补造部署版本。原科学源码和原选择规则不变。

另行准备的 accepted-half 公共图/伴随核验只消费既有完整数据，不生成新模型、VJP、codec或恢复端点，与已退役原计算有不同源码、输入与目标。其结果也不会充当第二轮恢复结果。
