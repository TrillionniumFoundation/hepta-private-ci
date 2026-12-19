# Q3 encoder-memory worker／parent／物化独立静态审阅

结论：在下述已读冻结范围内，未发现阻断；本审没有改源码，也没有执行候选、AST、模型、H、CI 或 ref。
这是 prepared 源码审阅，不是实际 Q3 产物验收。ROOT 已另报真实作业完成；该实际结论不从本 peer 推出。

## 冻结原件与读审范围

- 总包 fa879a63e1fb74a04e2429a83399673d380d8639 的 33 件均正常 Git 全字取得并独算 bytes／SHA256／Git blob。
- worker c79fe77ca36e9f4a07de19119bd9dbddadbfac20：完整 769 行／45,650 B。
- parent b199f561908543f98b628f0e72715026a839492c：完整 700 行／45,569 B。
- materializer 564a8b667933f7e57cb4362e2952d17dc2415e83：完整 108 行／6,686 B；完整合同 29 行、预算 137 行及请求／RUN／caps／闭包。
- tree ae8ae423f7811f6b896e9da2039fe07a426b9b0f：完整新增 115 行与被复制的旧 build_tree 81 行；旧 18,204 B／359 行精确前缀核同，不冒称本轮重新逐行解释旧全文。
- model 281650ab9c84f747bf87d44b771c5837e12ae51b 保留 Q1 原字及已读调用接口；本 peer 不重复 799 行模型数学审阅。
- 独核 ba2e225edd692041cdf892dd87f656323ced8d86：324 项当前纯数据谓词全部通过，另保留并更正一项本 reader 的字段投影误判。

## 差分、数据与身份

- W 13 组、P 32 组（34 次出现）正反逐字恢复真实旧 W95345／Pc686；删除块按精确中间前像插回，不猜反向锚点。
- stager 1 组／10 路径、RUN 4 组、manifest 13 组均正反全同；tree 仅追加 6,461 B，复制 builder 的 6 替换正反同。
- 9 源 211,159 B＋RUN 27,837 B＝238,996 B；18 物化件为 10 新＋8 既有，总 386,759 B，stdin 520,578 B。
- 所有 18 项 base64 完整解码、再编码、长度、SHA 与实际闭包均核同；单项≤262,144 B、总≤524,288 B、stdin≤1 MiB。
- 实际 CREATE 使用 data_base64／expected_version=absent，PROCESS 内 source／stdin／SHA 与原文件逐字相同；物化不调用候选。
- 51 外部原件 15,894,538 B＋实际 RUN＝15,922,375 B；即使用 131,072 B RUN 上限也为 16,025,610 B＜16 MiB。bank／环境来源准入另计。
- 729 B Q1 terminal 是外部已固定原件，不虚增第 19 个 staging 输入。来源摘要或 terminal 声明本身不认证 native 作业。

## 实际调用与验收语义

- accepted ef11 与拒绝 seed 95899 分账。Q3 参数完整等于 seed，115 个 policy 词仍冻结；新的 decoder route 是独立 functional model，不能只凭相同 weights SHA 当成旧模型。
- 每棵新树真实 initial 的 h0 被复制为只读 c；text head 读 c，非 text head 仍读当前 h。各 innovation 仍由原 model.head 使用；没有把 target 或隐藏节点 ID 当输入，也没有复用 emission 结果。
- actor 仍读原 h／requested mask；完整 73 叶、合法 STOP／失败／零概率路径保留。实际输入为损坏 caption 恢复条件，32 文本原件对照见 1d705f6ab6fbd98f9f5c62ec08fb5b5827921214，不称 video-only。
- baseline_train、seed_train、baseline_eval 共 24 树及 3 interval 原件明确 cached；不重新包成 fresh 推理。eval 原字可在来源准入时被读取，评分只在 train 决策落定后使用。
- 新鲜 candidate_train 8 树＋retained_eval 8 树：1,216 head／codec、144 policy、128 advance、16 initial、1,168 叶评分、2 strict interval；bank 的 128 次输入 validation decode 另列。
- train candidate 用自己真实计数 law 与 accepted 的固定基线比较，保留严格 CE、四质量 B、完成条件和 seed 不变性门；不沿用旧 θ 的概率法则。
- 不变性对照覆盖 72 actor 节点、584 叶 counts、456 非 text 原 payload、24 root text、152 text root-innovation 对照、152 target text 及 608 head 参数记录。
- HOLD 必须返回 accepted checkpoint＋旧 tree route，且与原 baseline_eval 保存字段相同；COMMIT 使用 seed checkpoint＋新 memory route。后续 eval 不得追改决定。
- parent 重新校验实际 F32 概率→整数计数、73 路径、费项／Q32 舍入、保存 interval 端点差、μ／decision、checkpoint／functional role 与全 bundle。它不重新运行 actor、codec 或 exp/log 来冒充独立科学重评。

## 生命周期与容量

- 119 child＋5 parent/lifecycle＝124 成功文件；child 118＋自身 manifest、outer 123＋自身；partial 仍按原有边界记录。
- 16 个 bundle × 76 个 payload：每段≤32,768 B，每 bundle≤2,490,368 B；合≤39,845,888 B。3 个完整 checkpoint 合 9,925,476 B。
- 逐项 child caps 合 59,671,396 B＋524,288 B reserve＝60,195,684 B＜96 MiB，余 40,467,612 B；4 MiB 单件限制保持。
- 600 s 总窗口／576 s child 共享偏移、1 GiB、CPU100、nice15 不增；480／481 CPU 限额是各进程限额，不冒称独立聚合 CPU 测量。
- materializer 原 60 s supervisor／50 s alarm／128 MiB 保持。create-only、NOFOLLOW、完整 stat／SHA 回读、已有异字拒绝、失败前缀保全均未弱化。
- 容量证明不保证 RSS、时限或硬杀后的最终 receipt 可写；未知实际量保持 unknown。执行 complete／parent passed 也不等于科学 committed。

## 审阅负记录与边界

- 首次将含 data_base64 的 INPUT 项与仅三字段 STAGING_FILES 项直接全对象比较，出现 reader false；精确投影 path／bytes／SHA 后相等，源与请求未改，原失败保存在 checks。
- 一次展示嵌套 stdin 时输出截断；完整输入保存在工具返回与 store，后续按真实全部 bytes 检查。该展示不用于声称全文覆盖。
- 未覆盖实际 Q3 artifact／真实资源可行性、部署 owner、encoder 训练、自然 decoder 质量或总体最优；实际结果须按完整原件另验。
