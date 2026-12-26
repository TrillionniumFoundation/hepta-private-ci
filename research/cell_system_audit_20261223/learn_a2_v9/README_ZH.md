# A2 V9：实际 Reader／owner 资格及完整原件

## 已完成结果

此目录保存同一 555b6055d7ff17abf1e503821dd95f9839213511 源快照上的 A2 V9 研究适配器资格。它为下一轮 HAR 比较提供真实 Reader、三组件 CURRENT、Cell 和 Agentd 读取路径，尚未产生正式 HAR 学习结果。

| 阶段 | 实际原任务 | 原结果 |
|---|---|---|
| 构建 | 1a2a5616a3a-d253-16d14 | 退出0；392.507515240秒，CPU390.15618秒 |
| 资格 | 1a2a569542c-d253-16dae | 退出0；30案例，11正常、19预期拒绝 |
| scoped fix | 1a2a56fbfc8-d253-16e1f | just fix本身0，外层源范围检查1；两个已有生产文件被Clippy改写 |
| 原字节恢复 | 1a2a579574f-d253-16ee8 | 退出0；精确恢复两文件，18候选保持，保护输入通过 |
| 最终格式化 | 1a2a5797cbc-d253-16eec | 退出0；just fmt及git diff --check均0 |
| 原件收拢 | 1a2a57b9f1b-d253-16f31 | 退出0；1505个原成员，包括实际二进制 |

资格子进程45.850388337秒、CPU44.127177秒，单进程最大RSS164668KiB；这些不是整个cgroup内存峰值。实际133次Reader=64次train+69次owned，原journal207帧、207 witness，六次owned invocation有12次原CURRENT采样及payload读取。19个预期拒绝均在model-stage begin、Reader或native执行之前结束。资格中native调用0、正式数据0、训练实验0；未观察到未知完成结果。

V9仅把原错误的current-thread运行时改为Tokio multi-thread、worker_threads(1)、max_blocking_threads(1)，使真实blocking Reader路径能在正确运行时执行。V6/V7/V8失败及其成本另保存在../learn_a2_history_v6_v8/，没有改写成V9成功。

## 源码、格式化与二进制身份

实际资格二进制为73,264,664字节，SHA256 f447a5078ee05e42913efdf10d8a500a5528b035a84e3c5ab8953106eb34bf3e。原源manifest为460ca447d95612183d20856a9cc3cdbf535243f692a26c6ceb354ac149b6925d。

最终18文件manifest为71be599beed0488f3781bcd1a9c3076d4fd249c3446dde6b09402fbc999b9ed5；FINAL_VS_TESTED_V9.diff为215755字节、SHA256 fa20df87127a97a551613343e9c3c1f23d79a846d7c07e68808cc07ac7996bfb。root全文审阅其中12份，独立neuroscience审阅6份，均未发现语义变化。变化包括格式展开、use拆分与排序、合法尾逗号、等价表达式block；不能概称只有空白。

遵循仓库次序：资格→scoped fix→恢复范围外改写→最终fmt。格式化后没有重建或测试；已资格二进制仍对应原tested源码。归档中evidence/FINAL_SOURCE_V9/内的18份原文件和FORMATTED_SOURCE_MANIFEST.json记录最终交付字节。

## 归档与可审阅性

按PARTS_MANIFEST.json的offset依次连接parts内四片，得到1,501,862字节的A2_V9_ORIGINALS_WITHOUT_BINARY.tar.gz，SHA256 1e8cb49931387248902fa61973fc2efa60859d2e1a9f707ca480d52d14e446ba。解包后有1504个原成员、9,077,856字节：tested源码、最终源码、原输入/输出、journal、witness、原资格、build/fix/fmt记录、失败原件、runners及原完整成员清单。

本轻量包唯一排除成员为evidence/binary/learn_r1_a2。实际二进制及包含它的18,851,968字节完整原包仍保留于原Pocket4路径，身份详见MEMBER_MANIFEST.json和DELIVERY.json。原全包SHA256 c2b73c5e9a453256652c3049183989e56b3fb6d6b92643ea37fe282118ffe40d。

MEMBER_MANIFEST.json逐一给出此包实际成员；ORIGINAL_MEMBER_MANIFEST.json为原包的原索引，列出1504个源成员，索引本身另占一成员。打包逐成员核对bytes、SHA256和Git blob；pack_publication_originals.py及原outer观察保留。轻量打包不调用模型、Reader、native、Cargo或测试。

固定资格不是HAR泛化收益、学习方法优越性、七类细胞联合智能或RSI的证据。正式七方法×八seed×两代研究仍须完整A4协调器、实际成本终态和独立资格闭合。
