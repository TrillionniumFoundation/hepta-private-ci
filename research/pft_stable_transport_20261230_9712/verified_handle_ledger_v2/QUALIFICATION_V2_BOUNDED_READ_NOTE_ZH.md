# V2 有界读取修订说明

本修订仅收紧资格 operator 的文件读取上限，未执行新资格或实际输入。

保留 V1 operator、V1 source manifest、所有旧四核和 cleanup helper 的原字节。新的执行入口为 qualify_verified_handles_v2.py，冻结文件为 SOURCE_REVIEW_MANIFEST_V2.json；其入口说明优先于历史 V1 协议中的旧文件名。

差异：

1. bounded_bytes 保留原普通文件/非 symlink/size gate，随后 open("rb").read(cap+1)。即使文件在 stat 后增长，实际读取也至多 cap+1 bytes；len>cap 明确拒绝。
2. identity 的所有来源/输出库存读取改用 bounded_bytes。
3. freeze JSON 的独立解析读取同样限 1 MiB，避免该第二次读取遗漏限长。
4. CONTROLS 使用一次有界读取后解析，避免原来的检查与再次无界 read_bytes。
5. V2 source roster 同时绑定 V1/V2 operator 与本修订说明。其余 14 个既有源码/协议依赖字节不变。

这不是对敌对并发路径替换的完整安全沙箱证明；该任务仍限定受信任运行环境。原错误捕获、receipt、终态/成本和 12 项语义资格均保持原设计。当前只有静态 AST 解析；新资格执行=0、actual=0、NPZ=0。
