# ROOT：Recovery12 全原件验收与 Phase15 完整失败后显式恢复

## 完整原件与核对

Recovery12 job 1a28b681b7e-774e-6771 正常 exit0，输出完整/耐久。原 receipt 58971 B，33件 metadata 380346 B，总439317 B均已全收。
ROOT逐件读Git原文，核完整 H receipt、两批32小原件及4页同version plan字节对应。未把跨文件多次读取当原子快照。
4 canonical、16次单次严格206、实际新网络33554432 B；wall65.05543890176341s，CPU3.141885s，RSS35467264 B为原任务自报并与正常H身份绑定。
旧21855966 B partial未读取/复用，旧失败保留。ROOT只接收metadata，未把它描述为再次读取远端32MiB媒体payload；整视频publisher MD5仍待装配。

Phase15 job 1a28b2b59b1-774e-6687 原状态failed/exit2，stdout204693 B；5页同version原字无缝对应完整Git正文。
全16canonical/62parts中仅e224与e224_p1失败；15canonical/61parts成功。失败part RemoteDisconnected、单次请求、0 B、无HTTP响应；其它三个parent part原记录各报2MiB。
requested129338225 B，实际written127241073 B；wall215.52242097072303s，CPU10.782402s。258676450 B是声明存储上界，不是实测文件总量。
五份单独原records合计7134 B与完整receipt身份逐项一致，其它成功record正文本轮未全接；旧6MiB payload未读或复用。

## ROOT独验与恢复源码

350项业务/来源字节对应检查及60项精确source/binding/区间检查通过。完整409行source和45行历史peer已读，24替换正逆恢复旧6a3feb源码。
普通Mac data-only job1a28b812a2b-774e-6834，输入756964 B，完整stdout17085 B，43份原文的bytes/SHA256/Git全部匹配，exit0；两页stdout原件保留。
没有候选AST/import、模型、decoder或RNG；原H fingerprint/ns字节未由JS重新序列化替代。JS业务核对不对大整数stat进行数值相等断言。
原peer曾因完整失败正文未收而保持不可派发，此历史原文保留。现在ROOT已接全正文并核仅一个canonical失败，实际binding0311246的三身份全固定，PROCESS789d1c7逐字包含该binding。
新源bc8b79af30fd5d7dabfb4dfc3235d10939535b02只显式恢复e224，新4×2MiB GET，共8MiB网络/16MiB新payload，旧三个成功part不复用。
900s H、840s合作检查点、1GiB、CPU100、2线程、20s socket、无自动retry/nextstage均不变；旧失败保持。
已普通H create-only写入并完整独立读回25638 B，source SHA3358c1b6304cafe1005d902bdb8a2fa8685f9740f951b7f06963a51480b22ad1完全相同。
ROOT唯一新派发 job1a28b831068-774e-6844，digest12946b1d36facf58052092c827cc896c0801d7c445269ed9f4f17a4d42490e55，正常systemd launched/reused=false；结果另按实际终态接收。

## 并行任务与范围

Phase16 job1a28b77ed96-774e-67e9已正常success0/full/durable，stdout206500 B；其完整原件仍由接收任务取得，不在本报告预报媒体验收。
Phase14 successor job1a28b7d412d-774e-6815则failed2/full/durable，stdout209300 B；保留旧未知和当前失败，正在取全失败正文。
最终173canonical/16完整视频、64-forward bank、训练、真实全局收益均尚未因此成立；没有改旧失败为成功或unknown成本为零。
