# V2 固定协议：当前接受模型的原始 F32 actor 记录审计

## 数据与冻结

固定研究源为 `38a12d6bd2631c18ff9316236b129301fe766b10`。对象是已接受 checkpoint `677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8` / functional `c836a1be573d0fca8623ee02feaba025ad17cb27e0d7ecae7c19ef24e26cfca1`。两包均用固定 commit 的 `git show` 完整恢复，原 Git blob、XZ/ZIP SHA256、大小、manifest 与所选树身份见 `CONTRACT.json`。

训练记录来自原失败前缀包中的 `train_candidate/tree_00..07.json`，开发集记录来自独立成功恢复包中的 `retained_dev/tree_00..07.json`。这是全部 8 个接受训练上下文及全部 8 个接受开发上下文，共 16 棵完整树、144 个节点、1,168 个叶与 1,216 个媒体发生。原失败包保持 `complete=false`；不把原作业改写为成功。包中的旧基线 8 树不属于本轮接受模型选择集。

准备阶段已读取包目录、schema、ID、checkpoint/decision 身份及部分首条记录，并为固定输入建立字节摘要；没有执行本轮逐节点概率范围/分配器/支持与费用界审计。V1 的数学常数已事先冻结，不按本轮数据修改。此处不声称盲检或新独立 final test：开发集已多次使用，旧记录还注明存在与训练文本重复的场景。

先冻结 `archive_inputs.py`、`audit_records.py`、`CONTRACT.json`、本协议及 `SOURCE_REVIEW_ZH.md`，独立静审后由 ROOT 推 Git。运行前逐件 `git show` 核同实际执行字节。原 XZ 保持固定 38a12 源路径，可由其他宿主正常恢复到指定 input-dir；不需要在新目录重复提交两份二进制。

## 固定检查工作量

1. 按固定 XZ/ZIP 身份和各原 manifest 检查全部 59+44 个保存文件。LZMA 使用 128 MiB 字典上限，单 ZIP 至多 64 MiB、单 member 至多 4 MiB；只在内存读取，不导入或执行原 worker/model 模块、媒体代码；仅在第3项重放已固定的纯 allocator 函数。
2. 核对恢复包保留了原失败 manifest；两份完整 proposed/retained F32 checkpoint 原字相等且 SHA 为 677ddee8；重算已有 canonical functional identity，核对原 legacy model、codec 和 tree 字节与其绑定。核对 actual actor 的四行 bounded-logit policy 仍与 V1 相同。
3. 对全部 144 个原 `policy_f32_hex` 解码五个有限正 F32 词，按精确 Fraction 检查 max<21min，再核对原 allocator 的 AST 单函数与独立奖励子集选择器及保存 count/归一化概率完全一致。检查完整五动作菜单、count≤10 和排除 `(10,3,1,1,1)` 的全部排列。
4. 保留每个原 `state_f32_hex`、budget、原 coupled mask、概率词和 count，另记录精确配额余数间隔。间隔为 0 时如实记录；它不是参数距离、光滑性或 F32 actor 全域误差证明。完全相同保存 actor 输入若出现多次，要求原输出一致，不将该检查称为共享网络可实现性求解。
5. 从固定九节点重建每棵树全部 73 叶的路径、payload 索引与整数 count。核对 76 个媒体片段的原字摘要、持久 c 文本路由及实际三个文字支持；复算保存质量给定时的联合质量、费用、reward 和 Q32 舍入，不调用原 target scorer。
6. 核对 V1 条件下 A0≥184、A±≥33，初始/首次保留/末次发生的整数质量分别至少 184/12/1（分母1024），以及 Efee≥199/1024、Ereward≤825/1024。η=1 CE 的上界来自该已证明 Jensen 链；本轮不重新计算 CE、一般 NDU 或32floor接受决定。

## 运行和资源

这是保存证据的标准库 CPU 审计。模型 forward、encoder/generator/actor 更新、autograd、RNG、媒体生成、target scorer 调用均为 0。它不会替代后继实际 actor forward 或新模型验收。

```sh
python audit_records.py --frozen-commit FREEZE --input-dir inputs --output-dir actual_v2
```

FREEZE 必须为 ROOT 实际推送的 40 位 commit。输出目录必须不存在；程序保留 `RESULT_V2.json` 与全部已完成的 `CURRENT_NODES_V2.jsonl`。任何不一致或 60 秒 cooperative wall 预算退出均保存 FAIL 和已完成前缀，不能称全 144 节点通过；没有修改或覆盖 V1 输出。运行宿主的 hard process/group 限额单独记录，本脚本不冒称已施加。程序记录源码字节摘要与声明 commit，ROOT 仍须独立进行 Git 对象绑定。

本轮停止条件是全 16 树检查完成或首个失败/预算退出。没有自动增加样本、改变门、搜索参数或重试。若准备下一轮训练，必须另冻候选来源、预算、当前 κ、选择规则和实际 forward 验收。
