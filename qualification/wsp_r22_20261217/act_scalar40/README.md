# ACT40：可审阅的捕获与标量解法对照

**当前状态：PREPARED_NOT_DISPATCHED。** 新的 40 行激活尚未读取，模型尚未执行，直接法和 PGD 尚未拟合。已经完成的是锁定协议、可执行源代码、独立原源码/参数身份审查与 10 项纯代码数学检查。

## 执行顺序

1. 根代理审阅 CAPTURE_LOCK.json、EXPERIMENT_LOCK.json、capture40.py、solve40.py 与本方案。私有原样请求已保存，公开只保存其 SHA 和稳定 key。
2. 获准后只派出该固定 key 的一次捕获请求。它在独有目录 create-only，使用实际 pocket4 已有 Torch2.13 CPU 环境；4 GiB 内存上限、导入前和加载前均要求 MemAvailable≥4 GiB、CPU 200%、nice15、300秒 supervisor /240秒合作上限。每行 batch=1，最多40次 attempted forward；成功与尝试分别计数。
3. 原 closed source、40个 ID 次序、标签、原 cutoff、候选 profile、父/源 safetensors、base、120份 job-pinned Python 源码、上游 Laya code blobs 都经绑定。只读 source 中已列出的选中原 plan/qualification/prediction/outcome 文件，不重新扫描或生成来源。保留每行私有 NPZ，最后才封完整 40 行缓存与 accepted receipt。
4. 捕获不计算新质量分数或拟合参数。原始输入、标签、权重和每行 activations 都只留私有目录；公开结果仅 hashes/shapes/计数/成本与原 profile 范数。
5. 只有成功、全部40行且身份一致的 receipt 才能给 solve40.py 填入唯一 NPZ/receipt SHA。算法、数据顺序、预算、温度、两个求解器、落盘规则和指标已在读取此缓存前固定。分析只加载 ACT 最后一层与矩阵，不构造完整 Laya/encoder；它需要1.5GiB cap、live2GiB门、120秒/100秒上限。
6. source head 的全部40行逐位基线门先于拟合。直接法与80步PGD只改B的两个字；实际三层完整范数双门先于候选 head 回放。任何失败均记录，不以新 key、缩半径或换样本自动补跑。

## 本次来源与旧四态的关系

40行来自原 source94 的闭合 ACT 配对数据，与先前4条PRICE训练状态不是同一批。4态已证明/诊断的推荐阈值不可达结论不会自动外推到这40行。原父4态缓存在本包仅用于固定 ACT base/首层/完整父因子的身份核对，不把其中任何状态当作新40行激活。

原40行由已有394条闭合记录确定性选出：20个少数类正确记录，各配时间最近且不重复的错误记录。没有对其抽样概率作随机假设。自然分布正例20/394不能直接作已校准 prior-correction。详情见 ../act_loop_followup/SELECTION_AND_NEXT_FAMILY.md。

在实际 dataset.encode_rows 中，tokenizer 输入只取固定 state 与 question；parent_correct/target_class 不进入文本。这是源码数据依赖事实，不是通过重新构造标签得到的保证。新捕获使用原 closed-ACT 分支的 RAW 默认编码、eval/no_grad、CPU两线程、单行、F32、确定性算法；不宣称与原 GPU paired Adam 训练逐位等价。

## 解法公平性与成本

两个方法共享相同40行、source A、温度、正则/预算、标量自由度、工作区间与投影起点。直接法使用解析导数做标量求根，省去网络反向传播。直接法最多80次全批导数求值，PGD固定80次；边界或平坦情况实际调用数如实记录。求解前基线head40次，另40次base操作数核验、40次内层点积特征提取。预算通过的每个候选再做40次最后线性head回放，全部为零encoder。

这对照回答的是“原预算内固定A的一维CE问题，单调求根相对80步梯度还差多少”。它不冒充原66个ACT因子的80步训练复现或通用 Weight-Space Programming 胜率。source没有改成投影后的参数；投影起点单独报告。

## 现有资格证据及其限度

QUALIFICATION.json 记录6项解析logistic合同和4项F32精确范数检查、源代码语法检查、source B反对称/非零A的已有缓存核验。未安装本地Torch，不在本地假装验证真实 head/encoder。实际 runtime 的原类 AST 与 head逐位门属于尚未执行的远端管线，失败不能由这些小检查替代。

本包没有任何已发生的 ACT40 质量改善。NDU_TARGET_BRIDGE.md 已明确原native NDU在用，但它只接PRICE Brier事件；当前ACT目标与其支付目标之间仍缺可验证桥接。
