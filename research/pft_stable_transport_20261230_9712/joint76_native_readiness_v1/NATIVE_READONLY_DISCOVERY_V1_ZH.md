# 联合 76 列候选的原生验证：只读发现与最小接线 V1

状态：准备材料。本次没有导入科学模块、读 checkpoint 内容、解码数值数组或 NPZ、实例化模型、运行 forward、下载、安装、调用 HeptaRuntime/云、派发 CI 或更新 Git ref。下一项需要取得的是已冻结联合 F32 候选的真实模型输出。

## 1. 具体执行前缺口

本地默认解释器报告 Python 3.12.16、NumPy 2.3.5；系统解释器报告 Python 3.13.5、NumPy 2.2.4。两个解释器的 importlib.metadata 均找不到 torch、transformers、tokenizers、safetensors、huggingface-hub 发行元数据。没有尝试第三方导入；结论限这两个解释器，不扩张成整个主机没有其他环境。

任务 workspace 枚举返回 95 个文件、30 个目录，没有 safetensors/pytorch_model.bin 文件名，也没有 28,143,920 B 普通文件。未跟随目录符号链接，未扫描其他任务或主机。文件 lstat 没有错误；os.walk 未设目录错误回调，因此此记录不是原子或权限完整的全树证明。

HF_HOME / HF_HUB_CACHE / HUGGINGFACE_HUB_CACHE / TRANSFORMERS_CACHE 均未设置；XDG_CACHE_HOME 有明确值。已只读检查由它得到的常见 Hugging Face 根及 hub 子目录、任务 workspace 下对应两个目录，四者均不存在。完整路径与原工具返回放私有身份记录。

固定 checkpoint 是 revision f1545025bb394553a7f4e547db0874886f05ef9c 的 model.safetensors，28,143,920 B，SHA256 116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1。旧 31,448,929 B RESULTS_ARCHIVE 明确没有 checkpoint；恢复该包可补原生基线输出，不能同时称为恢复模型。当前没有可背书的本地 checkpoint locator。没有据此重提旧 UNKNOWN fetch，也没有发新获取请求。

## 2. 固定来源与旧实际环境

来源提交 cd22ed74ebb6943f146a3e62225a9d8e825d9a96：

- 实际 OPERATOR_RESULT.json：blob f4395f631e0f3e0ed99b2c990f3c994500816ab5，37,824 B，SHA256 d04f93e91cb406d2e3b3a8b13682062b22816d863129624a6346ef13b3c86def。
- 实际 RESULTS.json：blob f7c403f449bb970dbd7dd1cd5c9ac3ef8089ff3a，509,760 B，SHA256 6738b18e664cedeba03f5e790290252b7b7285f0a0d25593ec251042203f3f2e。
- 11 份代码/协议/config/software 文件全文已读、各自 UTF-8 SHA 已核，全部逐项等于实际 operator 的 source_before 身份。精确 blob/bytes/SHA 见 SOURCE_IDENTITIES_V1.json。
- 完成的数组审计 JSONL blob 2ad6d9d38c65dedd55ed0a678379b362f840be85 只作 JSON 结构/元数据阅读，未解码其中 raw capsule base64。

旧成功环境是 Python 3.13.18、NumPy 2.4.6、Torch 2.14.1+cpu、Transformers 5.24.1、tokenizers 0.23.3、safetensors 0.8.0。原 GPTNeoX model/config/tokenizer 类来源 SHA 分别为 9368cb5bdcbc5703193a1e7c5ac0aa22ea6d167878ad8e09c31f185e668fe6ae、96d4f38cdbf4ecfcde2efe4b9268fac045cf47172e5f9166db55e99cef064ba2、549558bec945935b4c7e0938d52ad7485eec072c825a65697b5d8c44613a3c52。这个历史环境不能当成本地或下次 Colab 已就绪。

## 3. 可复用的具体源码

下表路径相对 research/pft_stable_transport_20261230_9712/kl_science_and_hia_v1/science/source/。

| 来源 | 已读范围及新接线 |
|---|---|
| science/run_kl_comparison.py 73–117 | config、eager attention、CPU/F32、单次 safetensors/strict loader、76 字段父状态。新 driver 保留此链；不调用旧 perform，因为旧 perform 会重新构造 KL patch 和执行旧六阶段 |
| science/greedy_loader_compat.py 64–145 | identity 或唯一 embed_out.weight→lm_head.weight，无碰撞、完整 shape/dtype、getter 与注册 lm_head 同对象、strict=True 一次。保留 helper/POLICY 原字节，不使用 strict=False |
| science/kl_native.py 31–111 | 单个官方模型调用，显式 attention_mask/position_ids、use_cache=False、head pre-hook、最后位置完整 logits/hidden、attempt/return/validation。新 driver 另硬限88次/680positions；不用的两旧 stage 为0 |
| science/kl_native.py 113–147 | 每阶段完整 F32 捕获及失败已有输出留存。使用新目录；保留旧 stage 名时明确映射为本次 joint candidate，不混成历史 KL 运行 |
| science/kl_native.py 150–167 | 真递归 greedy，把实际 argmax 接入下一前缀，最多三步、EOS=0；不是 teacher-forcing |
| science/kl_metrics.py 13–29 | 完整词表 competitor/argmax、F32 差 exact Fraction、margin≥1 |
| science/kl_metrics.py 32–69 | 三个编辑坐标精确差、全未编辑 logits 字节保持、≤1/5000与原argmax、点态oscillation²/8 |
| science/run_kl_comparison.py 152–165、247–287 | 一次三行index_copy、非head参数身份、finally父恢复及源/输入/软件前后核验 |
| science/kl_metadata.py 116–132、142–201 | 固定四目标/12前缀链、旧32身份及已生成新32 token合同；改用已保存token IDs，tokenizer操作0 |

旧 source roster、SCIENTIFIC_PROTOCOL/POLICY 都精确绑定旧六阶段与 KL 构造。新 driver 要有新的有限 roster/输入协议，不能塞字段进旧协议、猴子补丁旧全局变量或直接运行旧 main。这里没有修改原文件。原 loader 不遍历 tensor 值做全状态 finiteness 检查；它是dtype/shape/身份门，不能误称全状态有限性认证。

## 4. 完成已有数据接线后只跑新联合候选

新 rows 身份来自 Root 的唯一 stored-F32 R1：1,536 B，SHA256 3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7，行序[0,2502,4797]、shape(3,128)。本任务未读其数值。还应绑定R1输入/源/终态和Schur witness，不能只收裸行文件。

最小输入：

1. 固定checkpoint有效已有locator、config 698 B / f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17，以及正常核准的官方runtime身份。
2. 四组prompt/目标/12teacher token链和旧32保护token；CAPSULE.json已有准确输入、父76字段、hidden/outside/full-logit SHA及argmax。新32 token IDs已在实际RESULTS.tokenizer_partial_inputs及RETENTION_INPUTS.json（7987 B / d5320fe80f763e11d4bafa15cf8fb26477082e895313903ae96bbc54fdef0fe3）固定，无需重新分词。
3. 原teacher12/protect32/parent_new32的32条hidden。已完成42008 B raw capsule有这76条hidden；按原段身份使用，不重算。
4. 每条保护基线的3个原始F32 edited logits、argmax、未编辑全坐标字节hash、完整logits hash。旧32的CAPSULE_DATA.bin已有384 B protect_native_edited段（SHA256 2a5c4297e84574e2019caa310c7b75f40e43a73d1d27f38167565a1c5b4f4d50）及CAPSULE.json元数据。新32的PARENT_NEW32.npz在旧31MB包；本次JSON只有其身份与比较记录，没有可冒充384 B原值的独立紧凑记录。因此恢复原包后需限定只读单成员提取，保存原3值/argmax/outside SHA；不能从F64概率近似或差分反推父logits。该提取本任务未执行。
5. 完整输入manifest、新candidate身份与原stage/call-id映射。cached hidden不一致立即停止，不追加父forward补救。

候选安装为原样1536 B读取，不再cast、lift、SVD、投影或优化。原结果包不含checkpoint；恢复模型与恢复基线输出是两个不同缺口。

## 5. 一次 native 验收的有限预算

以下数字是已保存token元数据的计数，不是新forward：

| 阶段 | forward上限 | positions上限 |
|---|---:|---:|
| teacher | 12 | 120 |
| 旧32开发保护 | 32 | 210 |
| 新32开发保护 | 32 | 230 |
| 四个真实greedy含EOS | 12 | 120 |
| 合计 | 88 | 680 |

负结果可以提前EOS而少于88次，保留全部前缀/停止原因；成功四组三步序列必须有12次free calls。attempt/实际调用/return/validated分列，失败不自动重跑。

每次保存50304个F32 logits、128个F32 hidden、一个I64 call_id，共201736 B。88次raw payload为17,752,768 B；按现有每stage698 B保守头上限，四NPZ≤17,755,560 B。建议全部raw、metadata、outer回执≤24MiB，仍低于原normal profile32MiB。失败记录与数组不因空间紧张截掉后冒称完整。

模型初始化1、checkpoint加载1、strict加载1、候选三行安装1；tokenizer0、原父/旧V3/旧KL forward重播0、构造/RNE/solver/优化/反向传播0。最终父head恢复另计一次写和76字段核验。无需近似KL的log/exp；点态严格KL上界由真实F32差和未编辑坐标相等计算。

资源建议沿已成功native设置：1CPU、nice≥15、CPU450/460s、science wall480s、AS8GiB、CORE0、NOFILE128、create-only输出、完整wait4及失败cleanup。旧152次实际science子进程CPU20.634503s、wall24.312263244s、RSS605964KiB；只是选择预算的历史依据，不是新88次时长保证或速度结论。512MiB纯整数后处理预算不适用于Torch加载；AS不等于RSS保证。

优先正常HeptaRuntime Colab public-ml-600s-work1g-art32m-v1（原合同ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc，source262144/work1GiB/artifact32MiB/totalwall600s）。本任务未查账户/plan/下载；下次runtime和输入仍须正常准入，不能把旧环境当现态或重放旧UNKNOWN。若没有固定checkpoint已有副本，获取动作须由Root另行审阅准入；本报告没有执行或授权获取。

## 6. 实际闭合标准

必须真正取得12/12 margin≥1、4/4递归greedy目标含EOS、64/64保护logit差≤1/5000且argmax保持，并通过未编辑logits/hidden、参数、源/输入前后身份和父恢复门。执行完成但科学门失败是有效负结果，和资源/身份异常分开。

Root报告R1完成384casts、228残差精确零计数为0、192个保护坐标均在阈值内；这是fixed-feature stored-real层，不能填成native成功。旧new32已用于Schur约束，两组32现在均为开发数据。此次即使通过也不是全新留出验收或全球知识保持证明；后续新留出须另行冻结，不能把暴露过的64条改名为测试集。

## 7. 来源与留存说明

源完整身份、原OPERATOR/RESULTS、11文件全文阅读与actual source pin闭环见SOURCE_IDENTITIES_V1.json；本地完整观察及精确范围见私有RESOURCE_OBSERVATIONS_V1.private.json。原数据/模型/账户和凭据没有写入公共报告。

两次recursive-tree只读调用返回Transport closed；随后沿已知父tree做非递归root/research/project及有限KL子树读取成功，没有任何科学或未知作业重试。该发现只提供可审接线和确定的缺失项。0新native输出。

固定源目录：https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cd22ed74ebb6943f146a3e62225a9d8e825d9a96/research/pft_stable_transport_20261230_9712/kl_science_and_hia_v1/science/source

原实际结果：https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd22ed74ebb6943f146a3e62225a9d8e825d9a96/research/pft_stable_transport_20261230_9712/kl_actual_compare_v1/RESULTS.json

原完整operator：https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd22ed74ebb6943f146a3e62225a9d8e825d9a96/research/pft_stable_transport_20261230_9712/kl_actual_compare_v1/OPERATOR_RESULT.json
