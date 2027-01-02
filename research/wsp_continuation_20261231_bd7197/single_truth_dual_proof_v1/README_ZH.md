# Decision30：保存对偶的单行冲突与镜像反事实

本包是原三 LP 成功后的保存记录分析。最重要的结果是：IDEAL 唯一 truth 对偶权重为 1，可把三十行共同冲突收紧到 row24020109 的单行精确负上界。十二个原域支持包含两条错误动态保护、五条正确保护和五条非负条件。它不是最小不可行子系统，也不构成真实 backend 的排除。

请先读 SINGLE_ROW_CONFLICT_PROOF_ZH.md。完整精确支持在 SAVED_CHECK_AND_SUPPORT.private.json。两个原 metadata 提取只处理旧 TRAIN 的标签/角色/种子/保护元数据，浮点 token 保持字符串，没有 NPY/NPZ 或数值数组解码。

原 truth108/109 和两对错误保护都不是完全相同的保存有理行。source/saved_transfer_bound.py 给出仅依赖原保存 CHECK、30 truth 和原域成本/四行投影的严格预算传递界；它在本包准备期间未执行。此模块无 LP、模型、随机或字段生成调用，也不重新检验原 KKT。

下一协议固定原三十行 max-min margin，在原379、释放两错误镜像对的375域、此前 WRONG22 的357域上比较。原379结果直接复用，只提议两次新 IDEAL LP。原 exact_lp.py 可逐字复用，独立 checker 的行数/域分界须另版显式核对。所有结果前固定行集合，不根据 exposed64 或未来质量挑选。

COUNTERFACTUAL_PREREG_DRAFT.json 是待 Root 审查的计划，不是新执行许可或完整 owner。近镜像界尚未计算；两个新 LP 未执行；actual_backend_qualified=false、F32可实现性和真实NDU均未观测。不得把两条单独删除后见证失效说成可达，也不得把近镜像称作精确重复。

全部旧原件的树、blob、SHA 在 INPUT_IDENTITIES.json；本包不复制原外层 status 中的 launch_nonce。未更新任何 Git ref。
