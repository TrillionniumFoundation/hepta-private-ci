# V49 候选与不可变对象：独立审阅

结论：**候选原字与所声明观察截面的证据范围可交 root 发布选择；149 个对象均已具备精确不可变 Git blob。** 本代理没有建立 tree、commit 或 ref，没有运行 H、模型、数学核、科学 reader 或测试。

原候选来自 `ndu_theory/v49_publication_draft`，固定基准为 `07802c9fff0632356543b4101828cde55922b71a`。`CANDIDATE_FILES.json` 为 125,335 B / SHA256 `072561a40dba4d592deb6b8c8c3e681d02575873273b63dca71ea00c2c768af4`。本次不改这份索引、ROOT_STATUS_DRAFT 或任何被列入的原件。

## 原字核验

- 149 文件，共 2,311,317 B：逐文件完整读取，读取前后 inode/size/mtime/ctime 稳定；bytes、SHA256、Git blob SHA 全部与候选索引相同。仓内目标路径唯一，候选对象没有内部重复。
- 7 个完整 ZIP，共 480 个成员：全部读到 EOF，核 CRC、名称唯一和路径安全；6 个 SOURCE ZIP 的内部 MF 与所有 payload 全闭合，另一个是已审 reader R2 peer 归档。
- 独立核 draft 的 11-file manifest 和另一个 12-member draft ZIP，逐成员与本地原件相同。这个小 draft ZIP 不是 149 个候选的完整打包，原交接对此限定正确。
- owner 的 gzip 为 82,107 B / `ca651610f0d8bb873d94267092c9cb7dfbc0e976bd7216b8fdb317e2a82da0db`。完整解压结果与 941,821 B / `079544042993c02463ad09b143ce8367513d4f05babf741adc9bd8c03f56dcea` 的原 stderr 逐字相同；12 passed、328 skipped 和原 nextest run id 均在原全文中，不是由尾部摘要替代整档。
- EVIDENCE_INDEX 的 45 个来源描述均指向实际可读原件，相关完整 bytes/SHA256/GitSHA 均独立核过。所有状态稿相对链接落入候选、指定 V48 原路径或单独的候选索引；V48 87-blob 范围与 7 个去重项吻合。不将这个子树去重扩大为全仓不存在证明。
- 两个作者 metadata 脚本仅 AST/compile；没有执行作者检查器，更没有导入候选模块。独立元数据检查源码和结果保留在本目录。

## 结论范围复核

全文阅读了 129 行 ROOT_STATUS_DRAFT。三臂 R2 小型原件中的 receipt/status 均为完整成功，RESULT 均核 2521 logical captures，并分别保存 18 bundles/72 payload/18 hard returns、39 callbacks/10 commands/8 contexts。旧决策仍为 equal HOLD、Jpriority HOLD、NDU-only ACCEPT_IMPLEMENTED_WORD_ENDPOINT。

两臂四质量下限与第三臂仅 J 的不同规则没有被混合。三份实际 RESULT 都保留 exact-real 改善未认证、外部采用 false、无科学重算。reader PASS 没有被写成质量改进或全模型实数导数证明。

strict 两次实际失败、尚未收入该观察截面的 R3、owner 单项 12/12 与尚未完成的其余门、缓存安装与未执行的缓存资格、三角核安装与未计算的三个角、GC route 源安装/环境观察与未执行的路线，均正确分层。原 FULL94 running 是所链接的旧观察，不是实时状态。

8 个完整 reader ZIP 在该草稿里仅有远端 descriptor，其中 5 个失败、3 个成功；草稿没有谎称本地完整下载/逐成员复核。本次也没有把它们列为本地已审 ZIP。root 后来完成的三档独立全验证、strict R3 冻结及实际启动、GC 独审、baseline corner 启动/终态应通过 root 的另份增量原件追加，原稿保持原字。

措辞上的一项可选精化：§6.1 的实际证据直接支持“按当前 J 严格增益接受，不自动保证四质量逐项不下降”。其中“最大化当前 J”应读作目标方向，不能读成已求得全局最大点。本稿自身已明确否认全局最优，故不构成身份或执行 blocker；root 可在新增状态说明中采用前一种精确说法。

## 上传与提交行数

最终 `UPLOAD_INDEX.json` 含全部 149 个路径→blob 的映射和逐文件原始工具回执 pin。143 件由此次 create_blob 返回的 SHA 直接验证，6 件复用本代理既有精确回执或作者已封、当前原字仍相同的 immutable 回执。所有返回 SHA 都与本地 `SHA1("blob " + size + NUL + bytes)` 一致；上传错误为 0。完整工具返回或明确的复用依据分别落在 `blob_results/`，每批文件与父目录均 fsync。

149 原文件、路径、内容不变；没有自行把大文件换成 gzip，也没有执行任何提交。每件原字另存本目录 `payloads/`，functions 缓存同时保有完整 base64 分片，便于环境替换后的恢复。

行数按 UTF-8 且无 NUL 的文本计算：LF 字节个数，加未换行终行。二进制标为 null，不假装文本 added-lines 为 0。只有一件原候选超过 500 行：`EVIDENCE_INDEX.json`，82,110 B，1,833 行。该原 blob 已上传；root 可以按既定提交规则选择分阶段添加，或另存可逆原 gzip，但那是新发布选择，不在本次擅自改动原候选。

新的 `UPLOAD_INDEX.json` 自身使用每个文件一行的有效 JSON，总计 171 行，便于根读取和发布。它是精确上传清单，不表示 root 已经把这些对象写入任何 tree/ref。

## 交付范围

`AUDIT.json` 保存完整逐文件与归档成员检查；`LINECOUNTS.json` 保存全部文本行数；`UPLOAD_INDEX.json` 保存全部对象和每件 durable 回执引用。`PUBLICATION_REVIEW.original.zip` 打包上述审阅和回执元数据，不重复包装 149 份原数据本体。各原数据本体仍在持久 `payloads/` 与其精确 Git blob。
