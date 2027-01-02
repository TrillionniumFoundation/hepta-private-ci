# 当前存储证明入口

当前单记录 dirty flush、fsynced frontier、逐引用真实读回、写前扣账、性能快照边界均见 RECORD_FLUSH_PROOF_ZH.md。

前一 Schur r1 的完整存储论证原字保留于 history/schur_r1/EVIDENCE_CODEC_PROOF_ZH.md；其中逐新 token fsync 与事后计账描述仅适用于旧实现。旧 decoder / object / envelope 语法和逻辑原字还原条件继续原字沿用，当前 flush 与失败计账以新论证和冻结源为准。

没有执行新存储fixture或任何数值任务。
