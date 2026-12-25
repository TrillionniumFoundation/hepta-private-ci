# 固定运行库分段恢复 B2 v1 独立静态审阅

## 结论与范围

本版存在一项确定终态门缺口 F1，不能记为可执行通过。Root 已确认暂不建 AUTH 或派发，要求保留 v1并在独立 v2 中修订。其余已读 r03 字节链未见另一个确定阻断。0 H、HTTP、安装、模型、AST、Git。

完整读取9件源码52331 B（MF1408 B / 1d454f045c005a7d1b3e43a15501338fd08b5f7cf675c08aba27585af522b15f），另读原B脚本、ARTIFACT_PLAN、闭合失败RESULT/MF四件33895 B。共13件86226 B首末全文/版本/SHA/EOF相同。132710400 B partial没有在本审中重读；其pin与完整读取的原失败MF一致。原H退出1及完整终态为Root已给事实，本审没有查询H。

## F1：末次 SHA 未与已验证 artifact 相等

resume_common.finish 对所有 WRITTEN 文件调用 hash_file(... own_output=True)，把当前大小和SHA写入MF；该分支不检查expected SHA，也没有随后比较 range 的 result.segment 或 complete 的 result.archives。

若正确完整SHA检查之后、末次扫描之前artifact改变，当前代码可将新字节写入MF而仍保持passed=true并返回0。后继prior_ranges会拒绝不符的MF，但不补成当前阶段的成功闭合。原B的 all_archive_bytes_unchanged_at_final_inventory 门未保留。

最小修订是在现有末次hash后核当前mode的完整expected artifact集合及bytes/SHA，不增加读取或预算。失败路径仍保留partial和原首错，不能强令失败artifact满足成功pin。本报告不预先确认尚未读到的v2。

## 已核来源与 r03

CLI固定源码MF和AUTH SHA；bootstrap执行已核common/admission字节；admit完整核所有源码、mode/owned_output/actual授权、原失败H八键及原文件pin，末尾重读原输入。

旧RESULT4519 B / 0c1a784197dd0f3f8c2778a7c3d66fa7757fa731db17709f3e04e19f5b1dd613；旧MF260 B / 1d63e870d9c78a78cb1eb890bcdb14dd45ef597230c6197c06a904237b381188。实际首错archive_work_deadline，4次HTTP/3完整段，返回28901376 B；第四仅3735552 B。历史失败与费用保留。

r03完整核partial SHA后复制[128974848,132710400)的3735552 B，仅请求[132710400,137363455]的4653056 B；合成原8388608 B段并核ff000a784b6debf5dd2e7165165d0d0661432424b8b0f2b3a8ca19baede113f6。新后缀的SHA没有被伪造为预知，准入仍依赖原整段SHA。旧partial末尾再次完整核SHA。

原URL、identity编码、206、精确Content-Range/总长196260719及可选Content-Length均保留，无redirect/retry/full-body fallback。返回字节含越界探针先登记；read/close首错分列。阶段成功前完整段再次从文件核SHA。

## 后继、预算与终态

r04–r11要求真实闭合r03；complete要求九段H0/RESULT/MF。complete重读旧prefix及前三段各自SHA，旧第四片段不重复拼入，九新整段依序拼接后核完整原Torch SHA。NumPy/pip仅本地复制，九依赖按原LOCK固定获取。

各range H240/work210/final230秒、1GiB/CPU100、单GET、32MiB/8件；complete H600/work540/final580、九GET、512MiB/32件。最坏新串行H2760秒与原失败H分开。新正文73750175 B加原28901376 B为102651551 B，不含协议开销。

每阶段local读4096次/1GiB预留、open256；bootstrap另列三读196611 B请求帽。磁盘4GiB公式保留旧partial与全部新段。write_returned_bytes计artifact复制/HTTP写入，不包括save的RESULT/MF，不能单称所有文件总写入。

原输入末读、RESULT/MF、完整输出集合/数量/字节帽、stdout flush后deadline均保留；收尾失败返回1并尽可能保存FINALIZATION_FAILED。已有RESULT不能替代真实H0/完整持久双EOF。F1是这条末尾路径具体缺失的expected artifact门。

本包不准入C、安装或物理端点。原未知/失败不得作为成功前件；全部原件不改。依据完整静态源审提出修订，不运行资格替代源级问题。
