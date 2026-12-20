# Fixed55 完整 105 原件接收与独立保存数据核验

## 结论与原件范围

固定 normal desktop 科学任务 `1a291c5a0fa-774e-b2e1` 的 **105 个原件、35,181,602 B** 已完整接收/复原并逐件核对。科学目录为 87 件、35,131,084 B；carrier 为 18 件、50,518 B。原件目录是 `shared_audio_fixed55_f32_v1/actual_reception_complete/`。没有重新启动科学、逆查询、模型、编码器、codec、LP/DP 或 exp/log。

本次接收明确区分三条来源：

| 来源 | 原始路径数 | 完整字节数 | 本次证据 |
|---|---:|---:|---|
| ROOT 正常原文读取 | 9 | 162,473 | 原 version/完整 size/SHA/eof 与实际 UTF8 全字相等 |
| 已完整旧字节复用 | 36 | 11,714,162 | 本次 desktop 正常 file_info 全 size/SHA/version，加旧完整字节逐字核验；没有声称重新下载 |
| 正常纯数据 pack 后流式接收 | 60 | 23,304,967 | 57 个完整对象含所有别名，逐原件/别名全 SHA，原 fd/path 稳定性记录，完整 XZ/ZIP 再验 |

三组恰好覆盖 105 个不同相对路径。新包保留 57 对象到 60 原路径的重复关系；不是只保存 digest。完整可恢复映射 `FULL105_RECONSTRUCTION_MAP.json` 同时给每项实际原件 SHA、Git 原始字节身份、当前远端证据，以及确定的 Git blob 或固定归档 member 来源。没有声称跨文件原子快照。

## 新数据包的正常接收

只读数据打包任务 `1a291d88537-774e-b41c` 已正常结束；其完整 receipt 与 434 B stdout 单列保存。打包任务没有执行归档科学源码。

* XZ：4,556,460 B，SHA256 `1eb4ac1d1fba621b91c274d7657b885df11f9091fb51f6856fde4956114270a5`。
* 原字 Git blob：`a62b9844d669113253ed92c348dbe88fde10cd63`。正常 `create_blob(base64)` 返回与两套本地/纯 JS 完整哈希一致的身份；没有冒称额外二进制 Git 回读。
* 固定远端 version：`2050:57154898:4556460:1797743237297865157:1797743237297865157`。
* 70 块全部完成；每块核对固定路径/version、offset、size、next_offset、eof、完整 base64 解码长度与 chunk SHA。
* 64 MiB decoder memlimit、单 XZ CRC64 流、无尾随数据，精确恢复 ZIP **20,022,719 B**，SHA256 `3f26e860c0258b86c2defe3865900490bd9f52b040b77d1c3613a7265fe4fd47`。
* ZIP 恰有 58 个普通 STORED member：57 个完整对象加原字 reception index；逐 member CRC、size、SHA、精确 namespace、所有别名及最终 105 原件全 SHA 均通过。

XZ 80 次正常只读尝试中保留 10 次 SSH255；36 个 file_info 共 41 次尝试中保留 5 次 SSH255。15 个原响应完整保留，只有只读重取。ROOT 之前 pack 创建/读回错误与旧 exact64 接收历史另存原位，不混入这 15 项，也不改写。

## 三组独立纯数据检查

`restore_missing57.py` 实际完成 **695** 个字节恢复检查；`audit_saved105.py` 完成 **844,433** 个保存数据检查；`finalize_reception.py` 完成 **1,980** 个来源/完整范围与补充边界检查。这些计数是不同 reader 的已执行谓词次数，不表示不重叠的科学样本数。

### 参数、状态与实际完整输出

* 当前比较中心仍是完整 incumbent **677ddee8…60cb8**；candidate 与 retained 的完整字节相同，均为 **583913b2…496d5**。
* 全 827,123 个保存 F32 参数词均满足有限 box；只有 head2_b 中 **110 词**变化，逐词等于已冻结计划。其余参数字节不变，115 个 policy 词的 460 B 区间 SHA 仍为 `dc100bc72193e2615e83e28b01e9ea1767b5ca745df17eab45087453cc52965d`。
* 相对当前 677d 的全部参数位移平方为 **72790824357089195769 / 18889465931478580854784**，仅诊断；`parameter_R8_enforced=false`，没有新增半径门。
* 实际记录为 **一次 110 词安装、零新逆查询**；旧 64 全幅方案仍保留 UNKNOWN/HOLD。此次为已冻结 55 对原幅度、其余 9 对残差为零的独立协议。
* 安装回执自身明确 `UNVERIFIED_PCM`；真正完整实现证据来自其后 fresh 输出及本次独立原字核。训练 **152 × 16,000 = 2,432,000** 个 PCM 样本逐项满足 C=A+z55；没有以 55 个两坐标探测提前替代这项全域检查。
* 456 个训练非音频 payload 的完整字节和字段相同；按 action/innovation 路径对应，全部 h/policy/counts 与分支/费用/概率法则相同。音频导致原始 public-history SHA 变化共 16 个节点，保留这种变化，不要求原 history 摘要相同。
* 15 个音频 bin 的残差整数和为零，所有 16 个 F64 feedback 字节由保存 PCM 独立重组并核同；没有 clip/clamp。24 树各保 19 个 text/image/audio/video 输出；共 1,824 payload 全 SHA/连续 bundle offset 已核。

### 概率、费用、质量与接受门

从每个节点保存的五个正 F32 词独立恢复精确有理概率，再核 Hamilton D16 counts、完整 STOP 与两层 chance 路径。24 棵树各 9 节点、73 叶、8 第一层分支、总整数质量 1024；三个 strict 输入均由完整 584 叶按原紧凑 JSON 原字重组，其 SHA 与已保存区间绑定。

音频质量另以完整旧/新 PCM 和固定 target WAV 做整数 SSE 计算，55 对公式与实际 SSE 差逐发生相等。**19 个负 occurrence 原样保留，D_min=−1,415,790**；没有把逐 occurrence 或逐 pair 正增益变成接受门。

原 32 条 κ 通过完整旧 recovery quality 原件独立绑定到 **95899eacd…a9ce2**；没有替换为新中心 677d。current677d 基线和本次 candidate 的每 context/modality own-law 均值都按原法则精确核算。candidate 相对原 κ 为 **8 个正音频余量、24 个精确相等**。

严格 CE 使用保存的、完整输入绑定的区间，只重新做精确端点减法和两次 Q32 舍入余量 (2^{-32})：
* quantized gain lower：`7348745142322365168216852125460234631180323327331/392318858461667547739736838950479151006397215279002157056`；
* unquantized gain lower：`7257401289989183735829121823415466942451827543395/392318858461667547739736838950479151006397215279002157056`，严格为正。

没有重新运行 exp/log，也没有把保存的非音频 quality 字段说成重新运行 codec 评分。音频 SSE 是本次额外独立的保存字节算术核。

### 终态与开发集边界

原 actual science 与 collection 均为 COMMIT，三完整 checkpoint 和 functional identity 一致；`deployment_accepted=false`。完整 8 个 retained-dev 树/媒体/法则/区间原件已核并保留原开发下降记录，不以 train COMMIT 推出 dev 改善。

decision-after-dev 角色与调用次数是保存回执/冻结源码的证据，不是本 reader 重新执行的观察。此次没有用 dev 选词或改变 z；后续 A/B/C 开发差异分解将另封纯数据程序，尚未由本交付执行。

实际科学 cgroup 初/终快照均为 MemoryMax=1 GiB、MemorySwapMax=0、CPU100%；final systemctl 对精确 unit 显示 MainPID=0、inactive/not-found。unit 已 collect 后的默认 infinity 属性不拿来替换运行中的 cgroup 快照。外层 H/launcher 与科学 unit 是不同资源范围，未声称合计只有一个进程或共同 1 GiB。

## 出版与限制

本交付只保存 immutable Git objects；ROOT 唯一负责 ref/publication。完整原科学 normal terminal 由 ROOT 的正常启动/终态记录单列，不伪装成 105 业务原件内部的新成员。

另保留一次纯 publication reader 负记录：曾把过大的本地 stdout 当完整 JSON 解析而遇到工具的截断 Warning；科学审验早已 exit0，未受影响。改为有界文本块后对每件完整 UTF8 size/SHA/Git 身份复核，不丢弃这条错误。

本报告不证明全模型最优、自然总体质量保证、跨数值后端一致、真实所有权授权或通用 NDU 闭合。它证明的是固定 actual 的原件完整保全，以及上述保存数据与当前明确协议的一致性。
