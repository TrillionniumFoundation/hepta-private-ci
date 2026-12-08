# Native features-only 原件解码阶段（PRETEST）

新增独立 `FrozenSoftwareFeaturesV1`，无 estimated success/risk、校准或选择字段。完整输入绑定新 basis、公共 request、原 child response、全部原 operations、原 plan、完整 source manifest、实际父进程 elapsed。封装域是 `hepta.agentd.complete-frozen-software-feature-source.v1`，七个部件均有长度前缀；旧六部件带已训 readout 的源不能伪装为此新域。

本阶段原生 parser 独立核对所有1024原 JSON数字词法→IEEE FP32逐值无损、FP32LE完整tensor SHA、原 feature operation 的原向量 JSON SHA、对应公共 view/candidate/request、完整encoder/base/basis、实际 prompt原字节SHA和prompt token IDs。source code pins与原plan一致，完整source保留在1MiB以内。

单次进程只允许按原backend顺序的 asset verification、Qwen/Smol两个model load和两个Qwen feature forward，共五个 completed operations。两次真实forward和各自prompt-token费用必须逐operation从累计计数增量重算一致；任何已训readout、其他请求、额外操作、未知输出字段或未报告计数均拒绝。Smol原加载成本不被隐藏成零开销；host elapsed和完整原记录仍保留。

构造函数是crate-private，供下一阶段实际create-only原生process在核验terminal后使用。这里的typed observation只证明原件内部绑定，不单独授 CURRENT、Memory、Replay、ModelUpdate、Outcome真实性或采用资格。真实实际执行与native owners仍待接线。

配套两个原件污染/成本单元测试另一个小提交注册；它们是显式人工transport fixture，绝不声称Qwen forwards。尚未运行Rust gate/fix/fmt；父线会统一固定新source epoch再验证。原shared Desktop编译树未修改。
