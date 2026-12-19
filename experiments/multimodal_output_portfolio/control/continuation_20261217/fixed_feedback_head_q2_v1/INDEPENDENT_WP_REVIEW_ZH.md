# Q2 固定反馈 head0：worker / parent / 原件与资源独立静审

## 结论与固定身份

1. 最终准备包 `a2f1e376b55cd88aa0a1b7d2e1423cfcbd10a59c` 的本审范围未发现静态阻断；没有要求改动候选。实际完成、152 视图可行性、commit、峰值资源与完整收件均仍待真实运行。
2. Worker `95345bc8eb7165ce2e390977aa8d938e9b7da862`：706 行 / 40,789 B / SHA256 `aded856c1de73e329f5c7265345988eb756e07600a566ffa4f56c44b30895bdf`。
3. Parent `c686e35bda587b4457bf5b7851abbe2278953da6`：708 行 / 45,595 B / SHA256 `126afbe772c977f857b531195cbe08b66ebfc5efed106f6af2551c836cdb8c96`。
4. 本次接口固定最终 model `5619316db09fa2d7ae4e907d5b47ad8d66a55568`、manifest `197e9b767745edb9316b08b68b83279f61eb2485` 与 RUN `c97c0438616bc4d78aa2cc70108a955c94805308`。早期 80a3 索引保留为历史，未用其旧 M/P 身份派生最终请求。
5. 合同 `27b23b6af32eb01511b17cb3887f759e263ef69c`、预算 `7ff7505a0073fc57144875a3d936a3dd371fb178`、科学 PROCESS `957246645259531b7dc6ca778d2378ac777700b9` 均完整读取并核对应字节。

## 阅读与纯数据范围

6. 全文读 W 706、P 708、materializer 108 行、合同 40 行、预算 133 行，以及 SOURCE_CLOSURE、RUN、两个 PROCESS、CREATE、staging/caps/continuation 表。M 的 text_probe、repair_fixed_feedback、固定 private/view/context 与最终返回/时钟区间另逐段读；不冒领独立重审完整 Hildreth 数学与全部 696 行 M。
7. 全部 33 件最终原件正常 Git 取回或复用本轮已取的同 ID 完整原字，逐件独算 bytes/SHA256/Git；总计 1,546,354 B。大 INPUT/PROCESS 的 base64 与 stdin 作为数据解码/比对，不运行。
8. Q1→最终 M/W/P/RUN/manifest/stager 的 26/21/22/21/5/1 处定位差分均正反恢复整件；另核早期 W/P 与最终 context 小修的历史链。W 的 10 个、P 的 9 个未变顶层函数正文逐字相同；stager 唯一整行变更只替换 10 个 TASK 路径。
9. 附件记录 694 个本审纯文本/JSON/哈希/整数谓词，全真。这是限定数据核对数，不是 694 个模型测试，不代表读取全仓或执行候选。
10. 本审没有 AST、import、compile、Torch/codec/interval/head、候选、科学进程、CI 或 ref 操作。另项 ROOT 明确授权的 Q1 exact-path 只读传输与本评审分离，未把其未齐前缀当已验收 ZIP。

## 原始输入与比较基线

11. 51 个 continuation 路径互异，15,894,538 B；加实际 RUN 27,844 B 为 15,922,382 B，加其完整 128 KiB cap 为 16,025,610 B，均低于该新 continuation 的 16 MiB 界。原 BANK/runtime/origin admission 另计，不能将此数当全部读量或 RSS。
12. 47 个记录/二进制 tuple 逐一与已完整读取的实际 Q1 outer manifest 对齐；另 4 个 outer-manifest/RUN/source-manifest/terminal 用各自完整原文和 SHA 独核。该核对不等于此刻重读远端所有 51 正文，候选自身还须按完整固定身份读取和后查。
13. 正常 Q1 terminal `a6f033191f8239bef75740f54a934535d963ec23` 的 729 原字、job、exit0、complete/durable/log/无自动重试字段已核。它已在 ROOT 固定外部路径，绝不添加第 19 个 stage 项。
14. accepted 是完整 ef11 checkpoint；95899 是 Q1 已拒绝种子与 R8 编辑中心。两者 layout 角色分别绑定；115 个 policy F32、460 原字及原生成器其余参数的身份不混用。
15. cached baseline_train / seed_train / baseline_eval 明确为 24 树和 3 个原 interval 的引用。完整 73 叶法则、固定 μ 和旧 CE/B 字段作数据核；不称新 baseline 推理、actor 或 enclose。原 920 协议不改变。

## 真实视图、数值返回与新树

16. M 取八个真实训练 context 的 3 个 root 与八个实际 h1 的 ± innovation，共 19×8=152。每份 public h 从固定树的 16 个 F32 原词重载；private 只按既有 head 公式构造一次。head 仍接受 public h 与 sigma，没有把 private 重送再 tanh。
17. view_map 最终含八个 video_id/target 原字/SHA 的 context 映射和 152 条 node/sigma/public/private/payload 链；P 逐值核目标与实际 saved tree。目标进入训练约束，不作为 actor 输入。
18. before 全 64×257 F32、target-free UTF8 解码与原 seed 的 152 个 head SHA/完整 text raw 相等；三 root/context 还须已匹配目标。after 沿相同观察入口，成功保存全部前后 16 个 logits 文件和八个 private 文件。
19. 只有 head0 前 25 槽可改，109,225 F32 词；39 尾槽、其它参数、policy 都保持 seed 原字。P 全 checkpoint 比较限定可变字节，再用精确整数单位独立求 seed→candidate 与 accepted→candidate 平方距离；只前者有 R8 门。
20. after/feature/solver 共享 32 CPU / 60 wall 的同一次局部时钟，嵌于整体预算。普通检查不能抢占单个 native 调用；耗时可超限失败，不预填完成性。
21. candidate_exists 只表示有限内存对象。after probe 超时可使 repair 未返回 W，因此无 proposed checkpoint/完整 after 原件；W finally 尝试保 proposal 与已落前缀。最终合同已准确限定，不宣称所有有限候选必落盘。成功时才要求三完整 checkpoint。
22. 新鲜八 train 树逐项比较 72 个完整 policy-node 记录、每 context 73 counts、456 个非文本 raw、24 个 root text raw、152 个 after head/raw；不能只凭保存状态或 hash 宣称树不变。
23. 接受条件为：相对 ef11 的原 CE 下界增益 >2^-32、原四模态严格 μ 增益与完成门、精确 F32/R8/root 条件、fresh-tree invariants 全满足。seed 不先晋升，失败候选不授新的产品/owner 权限。
24. 一次 decision 先落盘，再 fresh 运行 retained 的八 eval 树；只作选后观察，不据 eval 追加候选。32 个代表按最大 count/最小 canonical index 选择，不按目标质量挑选。
25. 本轮完整新工作量为 16 树、1,216 canonical head/decode、144 policy、128 advance、16 initial、1,168 leaf scores、2 次新 interval；另 before/after 304 个 text head/decode。原 bank 验证 128 decode 单列。父程序只重放保存的整数/字节/JSON，不重评分 codec 或重算 interval。

## 完整原件、生命周期及请求

26. 独立重建全部 143 child 路径与 cap；含父日志/phase/receipt/manifest 共 148。child cap 78,731,620 B，加原 524,288 B reserve 为 79,255,908 B，距 96 MiB 尚 21,407,388 B；每件不超过 4 MiB。
27. 16 新 bundle / 1,216 payload cap 39,845,888 B；private 原字 9,728 B；before/after 全 logits 20,000,768 B；三完整 checkpoint 9,925,476 B。八 seed bundle 为只读输入，未偷算成新产物。
28. proposal 改为显式 256 KiB cap，view_map/invariance 128 KiB，decision/distances 16 KiB，verification/manifest 256 KiB。动态字段超 cap 会保实际失败前缀；上界算术不是全产物、时间或内存成功保证。
29. Parent 共享 576 child/600 whole 时限，原 group lifecycle/无自动重试及输入后查保留。实际资源需观察 cgroup≤1 GiB/一 CPU、nice15、单 affinity、每进程 CPU480/481 与 FSIZE4 MiB；没有 aggregate480 CPU 承诺。科学 PROCESS 的源/RUN SHA 与最终对象逐字闭合。
30. 成功是执行与原件结构闭合，不要求科学 candidate 被接受；HOLD 仍保 accepted ef11。原 ordinary/hard deadline 可阻止最后 receipt 落盘，完整结论仍需正常终态与 ROOT 全收件。
31. Materializer 源 `21112f7cfac7b8c8369b7ccfef41b094ffc628d0` 全文、CREATE 四字段与内嵌 source、PROCESS -c 同字、完整 stdin SHA 全核。18 payload 每件 base64 正规形/全 SHA/长度/路径对应均相同；10 新文件 222,764 B，8 外部旧件不覆写，raw 合 370,527 B、stdin 498,958 B。
32. Materializer 保 60 wall / 128 MiB / CPU100 / nice15、内部50秒与 1 MiB stdin / 512 KiB raw / 256 KiB 单件原边界。源码放 TASK 外；九源码/manifest加RUN为严格10文件 TASK，原件终态在外部读取。
33. 新模型数值可行性、uniform kernel 实际误差界、自然总体提升、全局最优、真实资源成功和完整148收件未被本静审证明；这些实际值保持 null 或原 false。当前无需放宽任何门，也未改变 Q1 拒绝结果。
