# EPIC Phase15 e224 独立恢复：静态同行审阅

结论：PASS_STATIC_WITH_FULL_RECEIPT_REQUIRED。当前未发现本次固定候选的静态阻断；当前 binding 与 PROCESS 仍含必要 null／REQUIRES，不能派发。本结论不认证尚未收到的 204693 B 失败正文，不替代 ROOT 的真实来源绑定或实际运行。

## 1. 精确审阅对象

| 对象 | Git blob |
|---|---|
| 409 行 source | bc8b79af30fd5d7dabfb4dfc3235d10939535b02 |
| 36 行协议 | 486b21941773293f3d326438e96fb137a0b37979 |
| 24 块精确差分 | 6477f1c7676cbb460f66b17aa4b979e56e9ab3a6 |
| 固定四段 plan | 6e5783b5abbe4561c0910f2e929f675f2bb4a299 |
| 未绑定正文的 binding 模板 | 1e932aeef753bbd67d52c66a8d0051b2410e9253 |
| 未可派发 PROCESS | 08262b40281c8f7cc9332813339875d480a100d5 |
| create-only binary_write 请求 | d7f5cbfcb0705e401d4e18b26038b5ff3324a350 |

source 25638 B，SHA256 3358c1b6304cafe1005d902bdb8a2fa8685f9740f951b7f06963a51480b22ad1。已全文读 source／协议／plan／binding／PROCESS，纯文本正向和逆向重放 24 块，均精确对应此前已审的 6a3feb6f1a89c92a3f60c629e7fadf0e011f9dcf。need、failure、encode、frozen_producer、transfer_part、assemble_extent 六个函数逐字不变。create 数据解码与本 source 原字完全相等，host=desktop，flat source 路径匹配，expected_version=absent。

## 2. 已实际读到的失败证据

完整读取五件原 record：e224=f7385eaec2aef0a3a9c104f1a54f318e1979be11；p0=80f5f1426a572da800882f8029c37f02045e4294；p1=0febfef72248b31095e4640b8d5ef3fa4b4c6010；p2=bc63088a41b5a41b25d9c7c064fc94f51a5eb556；p3=5e648a2cd2666e29aff92be2827a889306dad52a。原字 bytes／SHA256 均与源码硬针相符；未通过重新序列化替换含大整数的原 stat 字节。

e224 canonical 写入 0 B、SUBRANGES_INCOMPLETE、无 retained_path；p1 为 RemoteDisconnected、无 HTTP response、read／written 均 0；另三 part 的原 record 各报告完整 2097152 B。审阅没有读取或重验这三份 payload，因此只确认原记录及其字段，不声称本审已接收 6 MiB 原内容。

完整状态 6d047a396a0e5917904fbfd1cb50dd877bcf5d25 对应 job 1a28b2b59b1-774e-6687，failed／exit 2，非 outer timeout，stdout seen=stored=204693、stderr=0，complete／durable／terminal publication 为真。该状态不能替代 stdout 全文。当前本审没有读到完整 204693 B 失败正文，不能由五个 record 推出整个 phase 只有一个失败。

## 3. 未见失败事实不会被候选静默接受

源码在所有 GET 之前要求 ROOT 另行绑定完整失败正文的 bytes／SHA256／Git；模板里的两个 null 不满足该门。实际读取必须是完整原路径，正文 schema、phase、source630996、plan／prefix、完整 canonical 顺序、完整 part 顺序与正常 H 状态长度一起核验。

按原固定 plan 独立核得 phase15 为 16 个 canonical、62 个 part。候选要求全文恰好仅 e224 canonical 与 e224_p1 失败，其余 successful 列表、总请求和已写字节均相符；如正文另有失败，网络前拒绝。五份现场原 record 还须各自符合硬针，并与正文对应 row 去除 record_original_identity 后相等。这是未来可验证的前提，不是当前已经成立的接收结论。

## 4. 固定恢复与预算

四个新 Range 顺序覆盖 [83886080,92274687]，每段 2097152 B、无缝无重叠，总 8388608 B；URL、ETag、Last-Modified、完整对象长度均来自同一原 e224。新 part 与新 canonical 最多另存 16777216 B。旧三个完整 part payload 不被读取、复制或复用；旧目录和失败事实保留。

每个 Range 至多一次，严格 206／Content-Length／Content-Range／ETag／Last-Modified／identity，无 Transfer-Encoding；复用原正常 opener，不新增代理覆盖、镜像、HEAD、重试或自动后继。两个线程、20 s socket、840 s 检查点、正常 900 s／1 GiB／CPU100／nice5 与原实现一致。检查点是合作式约束，外层 H 终止和资源兑现仍需真实准入／终态。

新输出 create-only，part 以 O_EXCL 创建，完成后 fsync／rename／全盘身份复核；canonical 逐段重核、顺序复制并再全盘核。新 segment 的 SHA 不冒称 publisher 原 segment SHA，最终整视频 MD5／SHA 尚待独立 assembly。源码全段读取旧 metadata 的 cap 为 262144 B，容纳真实 204693 B；总 metadata 1 MiB、最终 receipt 256 KiB 不扩大。

普通失败保留已经写出的新前缀／原记录和错误；元数据发布失败令 complete=false。硬杀仍可能没有末端 receipt，此静审不新增成功恢复承诺。normal H 的身份真实性来自 ROOT 接收链，内容 hash 本身不授予权限或证明来源。

## 5. 范围

本次只做原件读取、原字哈希、JSON 小整数／区间算术、精确文本差分和静态控制流审阅；没有候选 AST、import、执行、网络 GET、H、模型、RNG、媒体解码或 ref 修改。全部自然输入／模型／encoder／science 接受保持未取得；当前候选仅是显式新恢复路径，不改原 phase15 failed 状态，也不保证本次恢复成功。
