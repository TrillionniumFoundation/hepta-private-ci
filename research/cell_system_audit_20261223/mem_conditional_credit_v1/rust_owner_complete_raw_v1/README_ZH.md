# MEM owner 原始执行链完整收档

本次封存包含 1,255 个原始文件、156,320,665 字节，连同四个独立收档控制文件组成 1,259 个归档成员。`OWNER_COMPLETE_RAW_V1.tar.gz` 为 28,606,653 字节，SHA-256 为 `c65dfc6c4c569e4714099e61c32fcda038d59724680c7e8a6163d1a44ef99d46`；60 个顺序分片位于 `git-parts/`，完整分片身份见 `GIT_PARTS_MANIFEST_V1.json`。

收档程序逐个重开原文件，与归档内成员按字节比较，并完整复查前后名字、stat 和 SHA 一致。权威 h 作业 `1a2a7b282c8-d253-1b228` exit 0，stdout 249 字节、stderr 0，无超时、取消、截断或重试；该收档作业本身的原始控制与日志另放 `packer-runtime/`，不会宣称归档自包含自己的未来终态。

## 实际资格

完整 Neuron 测试 403 项通过、0 跳过；17 个新增测试包含在 403 内。原 Nextest UUID 为 `1d0ead7b-fa73-402b-a2b2-195f81cf0099`。原首轮编译 exit 101 和第一次源码应用 exit 1 一并保留。13 个明确的原始 h 作业具有独立的 request、nonce、原始终态和完整日志。测试后的非 Unix 夹具修改、未用 Decoder 导入删除和 fmt 分别记录；不把这些修改说成已重新测试。

最终 26 个 owner 文件已作为产品 commit `daf747f89c32a3937db88c599522ef5842b191f0`、tree `971caa665985ffe346616a2023078ec9b2b28494` 推送。测试时的 parent `39d15a87b7b075578e1f837be9cbe26edb4d3055` 和 tree 保持原样；37 个源码身份为 26 个 owner 加 11 个继承 A。新原生 21 次链、Windows 分支、真实任务收益及 RSI 均不因本次收档而获得资格。

## 原件与费用边界

完整前沿是原来的元数据，不是整仓历史源码字节包。正式数据集、活动研究的 E 数据、工作树和编译 target 不在此包中。原始 JSON 直接按字节封存；64 位纳秒字段未通过 JavaScript 数字重编码。旧科学活动时间、CPU、RSS 与 I/O 缺测继续保留 null。原 full 作业 20,277 ms 为监督进程实时时跨度；编译、Nextest 和外层时长不能相加重复计费。收档本身只有元数据/归档开销，没有新增模型、Reader 或 native 执行。

重组时按分片文件名的数字序号顺序串接，再核对总字节数与上述 SHA-256；`ARCHIVE_MEMBERS_V1.jsonl` 和 `ORIGINALS_MANIFEST_V1.jsonl` 给出每一项原始身份。