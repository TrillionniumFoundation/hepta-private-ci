# Typed V2：一次在线输出与冻结训练树的条件等价

状态：独立候选，未 AST、未 import、未运行；不覆盖或改写已冻结 V1、V2、自然 bank 或原失败证据。
本包只新增 online_interpreter.py 和 run_online.py；模型、codec、树模块按 SOURCE_MANIFEST.json 原字节复用。
运行选择、真实输入来源和硬监督仍由 ROOT 独立准入，本文件不是启动许可。

## 1. 固定对象和输入边界

- typed model：91620b4daa31f7d36a7846b03a01f93424516f66；827123 个 F32 参数。
- codec：7f2c83f45169bc53bdc63029402d00bc070f9ceb；PNG/WAV/AVI 与 text EOS/UTF-8 规则不改。
- tree：15d0c6b38aeb922751cbaf5d9e2ab8a167adfa16；只调用 integer_policy/public_digest/pair，不调用 build_tree、evaluate_tree、oracle 或 strict_batch。
- 新 core：6ad6f4d0e0fe1def00e0f3271e306dfc35501afe；新入口：1f30cfce4933cc45968495ecf20486f84f845654。
- source manifest：18cc4c826810642737060165c232687565d1510c；SHA256 700ad4c3d36eedb7ac1457dfdce45826ee340223ecb5b20539e24a254b7809a0。
- 三个不变模块共 28991 B，五个运行源共 51927 B；两个新增源共 457 行，均小于单源 64 KiB。

调用方在读取 entropy 前冻结：checkpoint、完整 layout、单个 4×768 F32LE embedding、4 位实际 mask、source manifest 的 SHA256。
参数原件为 3308492 B；layout 最多 16384 B；embedding 恰为 12288 B。
layout 必须含完整形状/偏移、FUSION、static_output_feedback、参数 SHA；仅权重 SHA 不能区分 static arm。
参数均有限且绝对值≤4；embedding 均有限且绝对值≤1.000001；present 行的 F64 平方范数距 1≤1e-5；mask 为非空 0/1。
这些是输入格式门，不认证 encoder producer、媒体来源、训练是否完成或输入信息充分性。
首个自然训练 checkpoint 与完整 bank 仍须真实产出后才能指定；不能用初始化文件或合成 bank 冒称自然训练结果。
同一确定输入及参数下，本命题也可用于机制验证，但须如实标明 checkpoint 来源。

模型构造只建立零张量并逐字恢复 F32，不调用 initialized/propose/soft_partition，不重新抽样参数。
加载后再序列化须与原 raw/layout 完全相等；完成后再核参数、输入和五源原字节未变。
训练与在线之间的机器等价还要求同算术实现/ABI、确定性设置及实际相同中间字；版本字符串不能独自证明跨 host 位相等。
入口固定 Torch 2.14.1+cpu、单 CPU、线程各 1、deterministic algorithms；记录版本/线程，跨 host 等价字段保持 false。
源码通过同份已验 SHA 的 bytes 编译加载；这不是对恶意 Python 反射或并发写文件的隔离机制。

## 2. 10-bit 随机带及 73 叶分布

入口在全部固定输入通过后恰调用一次 os.urandom(2)，记录返回的两字节；取其低 10 bit，高 6 bit 记录后丢弃。
core 接收 bytes，不调用随机 API。记录中的 RNG 次数只指本解释器显式 entropy 调用，不计库或 OS 内部行为。
若两字节在固定输入条件下均匀且独立，则低 10 bit 在 0…1023 均匀；单次记录不能证明这一外部假设。
若调用方实际提供有偏或确定的 entropy，逐路径实现仍可复核，但不能沿用下面的概率结论。
不将 PRNG seed、OS API 名称或通过样本检验当作 IID 证明；不按质量重新取 bits 或重新选 checkpoint。

从高到低依次消费低 10-bit word：
1. 4 bit 选择根动作；按冻结 integer_policy 得到 k_i≥1、Σk_i=16 的连续整数区间。
2. 仅 refine 消费 1 bit，映射为 private σ∈{−1,+1}，供实际 head；STOP 不消费它。
3. 第一次 refine 的实际 bytes 解码后更新 h；再消费 4 bit，按该公共历史下的 ℓ_i/16 选动作。
4. 仅第二次 refine 消费最后 1 bit 供 head；其后强制结束，无第三次 policy 调用。

训练树中每个动作/符号标签叶的 1024 个随机带原像数恰为：
- 根 STOP：64 k_STOP；
- a、σ、STOP：2 k_a ℓ_STOP；
- a、σ、b、τ：k_a ℓ_b。
证明：固定动作槽分别有 k 或 ℓ 个取值，已使用符号各固定一位，未使用后缀分别有 64、2、1 种取值，直接相乘。
因此丢弃未使用后缀不会重新加权，也不提前消费供 actor 使用；总数与旧树一致为 1024。
根 STOP 叶索引为 0；令 j=2a+1[σ=+1]，一轮 STOP 为 1+9j；两轮为 2+9j+2b+1[τ=+1]。
即使不同标签叶生成相同 bytes，合并其概率仍成立；不声称 73 个标签对应 73 个不同媒体结果。

## 3. 确定路径等价命题与信息时序

固定相同五源语义、完整 checkpoint/layout、embedding/mask，并假定有关 F32 运算逐字确定。
则任意给定低 10-bit word 的实际四输出 bytes、path、公共 h、两次整数动作行及声明费用，
均等于冻结 build_tree 中上述索引的相应叶；无需在线展开全树。
证明采用逐节点归纳：h0 与四个 σ=0 初始 head 相同；整数 policy 的原 F32 字和精确 Fraction 量化相同；
refine 使用相同 head、emit、decode、feedback；advance 只接旧 h、动作、实际反馈、remaining 和 mask。
因此首次 refine 后 h1 相同，第二行以及最后 head 相同。STOP/forced finish 只选当前四个 buffer，不另生成媒体。
private σ 不直接进入 policy/advance；公共 key 为 (h0字,mask字,a,实际bytes)，不含 σ、target 或 packet ID。
entropy 和日志虽由可信解释器持有，model 方法的显式参数不含未来 bits；不把此接口限制宣称为进程级秘密隔离。
若两个 σ 给出同一 bytes，反馈、h1、动作行一致；这与旧 shared_public 检查的因果条件相容。

在线完整保留四个初始 payload 及至多两个覆盖 payload，buffer_history 留每轮四个文件索引。
最终四输出直接指向已保存的四个相应文件，不另拷贝一份，也不丢掉曾经覆盖的 bytes。
text 无 EOS/非法 UTF-8 仍保存为实际输出并记录 decoded_valid=false；不能删此概率分支或换合法文本。
非 text 结构解析失败、非有限值、超限、读写失败均是运行失败，不是 STOP；不补造未返回的 head/payload。
encoder mask 与 remaining 是真实输入/状态；合法菜单沿冻结候选始终为四 refine+STOP，最多两次 refine，不另外发明 mask 驱动禁行动作。

## 4. 费用和目标严格分开

沿冻结账本，初始四输出阶段费 8/64；每次 policy 费 1/64；每次 refine 费 4/64；completion 费 1/64。
完成路径的 numerator=8+policy_calls+4·depth+1，依次为 10、15、19；core 对 codec.fee(depth) 再作精确 Fraction 相等检查。
completion 是声明结算费用，末端不重新 emit/decode。max depth=2 不变；不是实测 CPU 或字节成本的换算。
在线不读取 targets，不计算 quality/reward/Q32/CE，不宣称实际输出优于旧 checkpoint。
将来给定同一固定 evaluator/targets 后，所得叶 reward 与旧树相同才可进一步继承其条件 partition；本包没有运行该步骤。
动作是“随机选择下一次 refine 的模态”；不是在隐含样本上同时加权融合四个随机收益的 physical portfolio。
也不把有限 decoder tree 的合法策略最优等同共享神经参数、自然总体或一般递归 NDU 的全局最优。

## 5. 独立产物子预算与失败前缀

本候选另设 256 KiB 产物子预算，不提高已冻结训练阶段 96 MiB 上限；若同一父任务合并，父门必须先从原总额预留此子额。
至多 6 个 payload×32768 B + events 16384 B + verification 32768 B + manifest 8192 B =253952 B<262144 B。
输入/源另计：checkpoint3308492 + layout≤16384 + embedding12288 + 五源51927 + manifest1088≤3390179 B。
这只是固定文件容量，不是内存/RSS。候选没有把完整训练树、targets、所有梯度或完整 bank 复制进本任务。
日志先记 head 返回 SHA，再保存实际 payload 原字节，再记 decode 返回；entropy 在第一 forward 前写入 events。
每条 event 和每个 payload 写后 flush+fsync；正常异常出版已完成前缀与 bounded traceback。
OS 强杀、写盘失败/文件大小门失败可使最终 JSON 不存在，部分创建但未登记的文件仍须保留，不删除重放。
成功必须同时有 exit0、完整 manifest、verification.completed=true、postcheck=true；不能只读 completed_path。
运行期每步检查同一 START+remaining≤576 秒；CPU 继承上限≤480/481，单 CPU；原600秒/1GiB/清理等硬父合同未由此子进程实现。
统计 CPU/RSS 在最终出版前观测，父监督另需记录完整生命周期及组清理；不保证候选在这些限额内成功。

## 6. 唯一未来验收，尚不执行

P0：ROOT 从实际训练/推理输入原件指定上述四个 SHA、实际 mask、运行源 manifest；保留选择记录，不用缺失自然原件制造替代 bank。
P1：原 argv 使用绝对路径、python -I -B、独立 fresh output；实际父硬限额/环境/结束状态/完整 stdout 与 stderr 必须回收。
P2：只读接收器核五源、checkpoint/layout、输入身份和未改回执；用两字节重算 bit offset、slot、动作、符号、叶索引及整数 count。
P3：从报告原 F32 policy words 独立 Fraction 重算 k/ℓ、tie 次序；核 4+d 输出、1/2 node、0/1 advance、10/15/19 费用、四 buffer 继承。
P4：全量读回至多 6 个 payload，与 manifest/SHA/实际容器内容核对；不把 hash 非零当媒体存在，不把聚合 count 当完整路径原件。
P5：若已有同 checkpoint/arm/mask/input 的训练树原件，则核匹配 h/p/count/head/raw/feedback 与同 leaf；原树只留 hash 时只作相应承诺匹配，不虚称从 hash 恢复遗漏 payload。
P6：任何失败原件保留，同一实际调用不自动换 entropy 重试；单一路径不验证总体概率或自然质量，不据此置 deployment_accepted=true。

建议 argv 形状（真实路径/三个输入 SHA 尚未提供，禁止当实际请求）：
python -I -B /ABS/SOURCE/run_online.py --source-manifest-sha256 700ad4c3d36eedb7ac1457dfdce45826ee340223ecb5b20539e24a254b7809a0 --checkpoint /ABS/model.f32 --checkpoint-sha256 INPUT_SHA --layout /ABS/layout.json --layout-sha256 LAYOUT_SHA --embedding /ABS/embedding.f32 --embedding-sha256 EMBEDDING_SHA --mask ACTUAL_4_BITS --output /ABS/FRESH_OUTPUT --remaining-seconds REMAINING_LE_576

所有 P0–P6 当前均未执行。没有 H、native/VM、模型导入、完整树重评、训练或随机样本新增。
