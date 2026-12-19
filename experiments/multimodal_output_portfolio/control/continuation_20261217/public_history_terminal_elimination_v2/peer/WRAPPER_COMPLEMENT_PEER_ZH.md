# Terminal-flow LP V2：wrapper 互补独审

- 审阅者：repo_audit_v2；对象为 Stage2 DELIVERY 88bf5eb9bd3b7ecd501d4765718b71724be0dcf2。
- 最终 Colab wrapper：2a93f46c497a32429cc3854ac8b052d77c03d0ef，245 行/179664 B，SHA256 f1286d8f50c8f90c226b487f504e5724ec7e39c9d4f603d4b29ef27db2fdc602。
- 实读完整外层245行（八个嵌入源码按数据提取、完整 hash/长度/Git 核对，不冒领重审其算法），35行合同、容量JSON、九处wrapper及四处desktop精确delta、PLAN与PROCESS。
- 继承已审旧37b026外层；本轮不替代 runtime 对 Stage1 terminal elimination、full dual/Farkas、380行checks与193行结构fixture的主审。
- 结论：上述 I/O/共享clock/输出边界范围内未见新增静态阻断。没有运行、AST、import、solver、模型、H 或 ref 操作；不宣称V2实际通过。

## 固定原件与接口

- 九处替换从旧37b026逐字重建2a93；四处环境替换从2a93逐字重建desktop a4de1de1d017e88c445b1a9c192912a131f9c7fa，全部反向恢复相同。
- 八个 module 原字符串与 MODULE_IDENTITIES 的三种完整身份逐一相同，新增 transport 真实列出，没有把八源缩称旧六源。
- 原 FIXTURES_RAW、EXPECTATIONS_RAW、EXTRA_RAW 与37b026原字相同，SHA全核；不执行内部case构造、评分或oracle。
- 新结构记录进入现有 generic.json，使用同一 budget 与 check callback；不新增第17个产物路径。
- need/checkpoint/check/encoded/save/expired/self_identity 七个外层函数逐字等同旧版。
- 本次首次纯文本reader未锚定LF，误把嵌入字符串里的 def 当外层函数，报 unchanged-wrapper-function-need；已保留失败说明并改为真实LF边界后核同。候选源未改，错误不属于候选执行。

## 共享时间及输出界

- 同一个 core.Budget(seconds=45)，deadline 再收紧为 START+45；新增结构调用直接拿同一对象。模块装载耗时也占 START 起点的剩余窗，未给每组重置45秒。
- 外层 alarm55、CPU55/56、AS256MiB、FSIZE1MiB、NOFILE32、CORE0保持；save 入口必须在 START+58 前。最终fsync可能跨入口时刻，正常60秒父限制仍是硬外界，不能承诺必有final JSON。
- Colab PLAN 的90秒是正常 plan 命令等待上限，传给 compute 的 --timeout 仍60；desktop PROCESS是 /usr/bin/python3 -I -B -u、60秒、256MiB、CPU100、nice5。
- 源自身完整读上限262144 B；两个实际wrapper均低于该界。NOFOLLOW/regular/nlink1/七stat前后/full-length原字保留；source摘要是观测，不单独认证外部来源。
- 输出严格16个已声明路径：10 case + generic + unknown + rejections + report + failure + manifest。前14件各65536，后2件各16384，硬形状950272 B < 1048576 B。
- 每次尝试先计 ALLOCATED/ATTEMPTED，create-only、flush/fsync；普通写保留32768 final reserve。失败文件不重写，unverified_partial_names保留，manifest仍排除自身。
- capacity JSON投影的纯序列化34379+8192+1024=43595 B，余21941；这是既定长度假设的投影，未独立重证所有算法系数的数值位宽，也不是实际输出。实际65536与总量门仍生效。
- written sizes/SHA不冒充独立原字重读；CPU/wall/RSS是publication前采样，硬终止与出版失败仍可能仅留prefix。
- 同profile/独立新进程/正常账户准入仍由ROOT保证；wrapper不向持久kernel施限，Colab/desktop互斥，不自动fallback。

## 证据

- 74项纯文字/JSON/hash核：7d4aa3b3f1938b43bf7ac284080fe756c6bc85c9；全部通过。
- 其中包括9+4双向、8模块、三原fixture、7函数、16路径与字节形状；不计为科学断言数或test pass数。
- 主算法与原count 2116、结构10项是否实际完成，继续待主peer及ROOT真实新run原件。
