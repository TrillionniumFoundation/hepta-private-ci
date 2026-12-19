# Margin 原件分层：准备中的纯数据分析

- 唯一输入是已完成单490包的本地 ZIP 路径、ROOT 原件确定的完整 ZIP SHA256，以及全新本地输出目录；当前 ZIP 路径/SHA/输出结果均未知，不填预计成功。
- 先核完整 ZIP SHA、268成员/CRC、265对象与8 XOR、恢复后的490原字及固定父manifest。只读来源；输出仅写新分析目录。
- 分析只使用保存的 JSON 有理 quality、leaf/payload索引、计数和状态/反馈原hex。不会加载 packer或模型/torch/codec/worker，不调用AST/forward/decode/scorer，不重新算strict interval或oracle。
- 四臂eval每个context分别输出四质量before/after/gain；P07_18 exact重复caption单列，其余七个算精确均值。8-context总值须逐分数等于实际verification。
- joint/static/factorized的round01/actual对round02/actual逐73固定路径对齐；首轮必须实际committed且作为第二轮old checkpoint；三臂584路径质量差分重组必须等于实际gate。
- 区分root sigma0、root±1保留文本、第二次text refinement。保存每条变化的path、原q、最后text的层/innovation、首动作/innovation、首payload SHA、feedback原hex、对应public state原hex。private feature/logits原字未保存，head只保原hash；不得以public state冒称private head feature。
- factorized总增量0会分成same SHA+size、换身份同quality、quality正/负变化；不预判是哪一类。每context比较19个实际text emission槽，共152；same identity是哈希假设下字节身份相同，不声称独立取到全部反事实文本原字。
- 不因policy count=0、STOP或fail删除canonical路径；固定mu始终8×73，不用policy概率重加权。
- 记录状态/反馈与变化的关联，不作单参数/单反馈干预因果证明。实际候选权重也同时改变；没有源字节的反事实不补造。
- 输出STRATIFIED_RESULTS.json和DATA_CHECKS.json。该管理分析不覆盖/修改原科学产物、不改变四臂/轮数/门/预算，0H/ref。
