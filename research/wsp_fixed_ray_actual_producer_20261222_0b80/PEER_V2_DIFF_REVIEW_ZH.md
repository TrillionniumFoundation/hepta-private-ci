# 实际缓存头部 v2：procfs 短读修订静审

全文读61行差分及v2草案，逐项核13文件身份，未导入目标或读取科学载荷。草案9,832 B，SHA `66a92118c39d605fea468ab2e6383dfa33bf779267b5ab5afbc6b10d73124f0c`；新numeric_profile 4,115 B，`ad1b75e05e3c57617bbc6f72a537c6d7f658b5a77b54bb09ec00a2e65dece74b`。

**无新增执行前阻断。** 新循环接受procfs合法短读，每次最多65536 B、累计计数在append前检查≤1MiB；到恰好上限时再读1字节区分EOF和越界，因此不会以零长read伪造EOF。描述符仍finally关闭；源库筛选、完整原字SHA、RNE/线程和后验profile要求未放宽。

独立比较确认仅METHOD、numeric_profile、run_once、prepare_protocol四件变字；事件/remote_root机械改v2；19个输入的长度/SHA完全相同，仅两份复制到新根的旧H元数据路径改变。候选、907次35,844,521 B读轴、153,968头部调用、两阶段、全部预算和实际赢家门原样保留。

另只读核原v1 H `1a29d2dca81-d253-9538`：durable exit1、完整624 B stderr/0 stdout、无timeout/cancel/truncation/log error；text=hex，失败原文明确scientific_file_reads=0及head_started=head_completed=0。它是已确认的环境读取实现失败，不是UNKNOWN、模型拒绝或质量失败。v2使用独立身份，不覆写原失败。

原完整静审未发现此procfs短读适配缺陷；本补充记录现场暴露的缺陷及限定修订，不回改旧审阅或把旧失败称成功。v2尚未由本审阅者执行；最终成功仍须该新事件原H终态及完整数据/数值门。
