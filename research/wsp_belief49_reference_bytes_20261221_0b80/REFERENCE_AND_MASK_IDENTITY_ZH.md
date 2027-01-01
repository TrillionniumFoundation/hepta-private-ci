# Belief49原件及177世界合法动作掩码恢复

本项只恢复已有的参数/manifest字节并统计已保存masks，没有模型、hidden/head forward、训练、projection、LP、DP或新世界。它没有重跑任何真实147或Belief实验。

## 来源与13件完整原字

原完整归档位于 ROG `/home/qian-qi/wsp0b80-ownc-head196-completed-archive-20261221/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip`，152,472,944字节、SHA256 `0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641`。其15,339,331字节索引 SHA256为 `05eda96ab841a8122705347b10f42952ea0f4cb1562a835b0747fd1a56e1d553`。恢复程序对归档做opaque SHA，不解开任何independent评价成员，仅解开明确列出的9件 `v3/fit/` 原件；每件同时绑定完整归档索引、原fit manifest与SEAL。

完整本地目录为 `metadata_v2/downloaded/`。13件总计320,842字节，`FULL_READBACK_CHECK.json` 对全部字节与SHA核验通过。重点身份如下：

| 原件 | 字节 | SHA256 |
|---|---:|---|
| direct_belief49__THETA.f64le | 1568 | `f6d3d33a3ddb68d5b5597d6a04bfbb7fdf40933ef7b7fd31aefd3920756eb1ef` |
| direct_belief49__HEAD196.safetensors | 1968 | `49c8cc4d21d5c8dec35b7852476654155b74f0a2bb9666384dca4c15ad81709b` |
| direct_belief49__HEAD196_MAPPING.json | 30260 | `f51588296473637e3325178ed8a6e20001ef3cc2cef6200e3a273a794cdc33c4` |
| THETA0.f64le | 1568 | `97999769775dcd1eb7c37e498500bcaf377a12d472343be36c718dc8124060c8` |
| REFERENCE_BELIEF_BODY196.f64le | 1568 | `2f91bb2fce687b09fdf4a07fac09275f8d9ddd00a58ac576f16ecea77982cb49` |
| ORIGINAL_PARENT_BODY196.f64le | 1568 | `f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033` |
| OUTPUT_MANIFEST.json（原fit manifest） | 126598 | `e1bf1cbdc7c7bab65d96dca98624d711ffad0d3d7ca1f7be088d110064a6797e` |
| SEALED_PARAMETERS.json | 5495 | `6b5bdd12dec92c9bec8534f46bcd162752eacc490dbcaf3852fdf71ede68671f` |
| RESULT.json（原fit RESULT） | 37673 | `fbdf9686e0ab50c1a995cdb00bac16d8a308fd00486ed4f88c0909790dc129e1` |

原SEAL明确 active_heads=`[false,false,false,true]`，rho²仍为 `7473634191514381335401/18889465931478580854784`。这套reference来自 `direct_belief49`，没有使用q147或joint196 reference替代。

## 纯字节布局复核

旧THETA是四行各49字的布局；safetensors的正文为连续192个W2字再接4个bias字。原header392字节、正文起点400。独立逐196项检查映射为双射，且每个THETA字与safetensors对应字完全相等。该检查不解码浮点数，不改变精度或参数。

实际Belief轴为正文索引144..191与195，49字均与父不同；其他147字完全相等。父body与已有own177导出所用父body SHA相同。这里证明的是表示与来源绑定，不是新权重的模型质量资格。

## 全部177已曝光世界的masks

只从固定own导出的CASE_INDEX和manifest指向的177份OWN_SAFE_INPUTS读取已保存masks，逐输入SHA核验，不重新构图或计算动作。共76,984状态：STOP、SUBMIT−和SUBMIT＋均在全部状态合法。

| mask[0..5] | 状态数 |
|---|---:|
| 100011 | 39547 |
| 110011 | 16660 |
| 110111 | 8121 |
| 111011 | 12656 |

原own OUTPUT_MANIFEST为96,498字节、SHA `7fa5bc6ef1fde7390510a49777c67382e48e9a5e5d93cc5d693ecbe3d1012c26`；CASE_INDEX为24,963字节、SHA `f2ff30585139283f3ae98fb0e1180ac0fc0000a787eb4ac0ea37c4855e58bc44`。每个case的完整mask统计与原输入pin保存在78,529字节 `SAVED_REFERENCE_MASK_RESULT.json`，SHA `bf6e6267b6eba7f94b6eb221029467f04cca435bc33d0de0d2ede5ed906db7af`。

## 失败、实际成本与范围

第一项只读恢复 H `1a29cadcb64-d253-8a80` 明确 durable failed1：原fit `RESULT.json`已被完整复制，最终生成summary使用同名，被O_EXCL正确拒绝。原件未覆盖，全部失败source/request/status/stderr保留。随后仅修正独立输出root与生成文件命名，再完成metadata读取；重复的opaque哈希、复制和mask计数明确属于传输／元数据工作，不能当成新模型实验。

第二项 H `1a29cb0f120-d253-8ab6` 明确 durable succeeded0；stdout512字节、stderr0、完整EOF无截断。该子进程 after-fsync CPU为0.549290679秒，wall为0.565104304秒，不包含H控制器、传输和第一次失败的未测CPU。第一次失败的CPU不能记为0。

一次本地映射检查最初将 `tensor_data_relative_byte_offset`误读成单个tensor内偏移，断言失败；按原映射定义修正为完整data blob偏移后，392项字节等式全部通过。旧失败predicate及修订记录保留；原工件未改变。

目前147V2仍只有正式future fence、历史结果未知，不能提供合格完整baseline。因此上述原件可用于后续协议准备，但不能独自触发真实Belief实验，也没有新的提升或生产NDU结论。Library配额已满，未重试上传；完整本地原字与Git交付承担当前保存职责。
