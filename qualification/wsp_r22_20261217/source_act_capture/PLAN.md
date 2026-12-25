# source94a 四态真实 ACT 捕获：执行前方案

**状态：仅准备，尚未dispatch或执行source模型。** 原父模型捕获不再运行。root审阅这些原件后才启动一个新、独立的有界作业；用户关于持续研究与推Git的授权无需重新询问。

## 为什么目标仍是94a

2026-12-17 09:08:42–09:10:54 UTC 的既有candidate树/用户服务只读刷新确认：114个稳定adapter、114个不同SHA，最新仍为9988B的94a8a227…；当前训练RUNNING0、guard活跃但处于resource hold。这里的“最新”是该已知训练candidate树，未称当前生产模型已激活94a。

新实际父capture52adec的ACT B=0；source94a的ACT A改变35字、B改变2字且均非零，不能用父全图结果替代源模型。这次专门补上这个实测缺口。原source94、parent52、base9d628、runtime08082、dataset3d433及四条选择全部固定；不跟随新文件自动切换目标。

## 原件与边界

- 原4条就是旧32训练态的前4条，顺序SHA0f5715e9…，token数381/843/837/842、7markers、horizon300s。
- 原32row scorer缓存及snapshot4记录了source94的first4 hidden/logits/probs；此次必须逐F32字匹配，同时其余764 hidden与旧parent完全一致。
- 新父ACT NPZ5e33dafd…和receipt4b6cfbbe…提供完整27数组的shape/dtype/SHA。捕获前全部核验。
- 所有原Python runtime、原verify_source_prefixes、完整base/tokenizer及上游source pins继续验证，沿用已成功的source closure；没有修改/AST重写生产模块。
- 先构造及恢复configured-parent，保存独立clone并与其完整6factor/ACT固定层精确匹配，再每个forward前恢复source94全部6factor。
- hook仅detach/clone并返回None；未改变模型浮点算子图或返回值。new source与parent代码的19处变更均列在PATCHES.json，逆向逐字恢复原父capture SHAfa651332…，证明未暗改其余路径。

## 唯一一次执行

CPU FP32、Torch2.13.0+rocm7.14.0、NumPy2.4.1、2threads/interop1、batch1、eval/no_grad，不改deterministic/flush模式。只4次完整source forward；尝试数在进入模型之前递增，成功数另记。失败保留计数，不将失败当成未执行而自动重试。

资源沿原真实父15.195秒/2.791GB参考冻结：4GiB MemoryMax，CPU200%，nice15，300秒supervisor/240秒cooperative，导入前和模型加载前均要求实际MemAvailable≥4GiB。正式受限作业与production服务隔离，不停止原训练/交易。HIA代理已确认其当前重编译在AI395，pocket4未有其运行模型/编译；真正执行仍以当时实时内存门为准。

全部输出写新create-only研究目录。原source/parent/base、输入、模块文件在前后均复核，禁止修改原artifact。所有raw权重/激活只放私有NPZ，公共Git只保存源码、锁、哈希、聚合尺度和数值差异。

## 新的验收门

1. 原features、postLN、source first4 hidden、source logits/probs与已存source缓存逐字一致，剩余764 hidden逐字等于旧parent。
2. 输入token/mask SHA与本轮父capture完全一致；source pooled768及第四confidence坐标与本轮父capture逐字一致。
3. ACT第一层与base-final权重/bias、父完整6factor逐字等于本轮父capture；source完整6factor在capture前后等于原source文件。
4. hook ACT hidden等于最终线性输入，hook logits等于实际cell返回；所有数组有限，未接受近似容差。
5. 任一门失败即结束并保存失败，不选另一行/模型、不放宽阈值。

## 报告内容及解释

每个身份分开报pooled的min/max/L2、ACT pre/hidden范数、两通道logit、第一层pooled/PRICE三confidence/marker/bias贡献。source与parent比较PRICE概率/logit、confidence、ACTpre/hidden/logit差异。比较是原缓存与新实际tap的NumPy F64数组/affine算术，没有额外Torchheadforward、优化或标签。

在pooled及ACT第一层精确不变的门通过后，第一层输入变化来自PRICEconfidence路径；最终logit还同时受ACT最后层权重变化影响，不把全部变化归因于PRICE。F64重构残差是描述，不升级为全族误差证书。四态均旧训练态，ACT0是正确性、ACT1是ESCALATE，不是Call/Put，也不据此评价NDU或实际交易质量。
