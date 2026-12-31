# 已知参数 Markov Q30 V1：最小完整发布投影

本目录只包含已经实际完成的 V1 及其证据。未执行的参数闭区间 box 稿不在这里。

## 文件分组

- source/：固定候选、独立 Fraction 参考、资格器、监督器、原 owned helper 和两份只生成 metadata 的冻结器；原字节不改。
- proof/：静态包含证明、同信息集风险条件、固定参数下有条件 logit 宽界、资源/codec 与统计边界。
- frozen/：原 42 参数网格、六诊断、12 ratio 和 42 拒绝的冻结输入、原 plan/argv、元数据与根审/批准。
- actual/：原 parent/child RESULT、FINAL_EVENT、INPUT_SEAL、WIDTH_BOUND_TABLE、CONTROLS、stdout/stderr、唯一外层启动/退出与29项只读对账。
- readonly-summary/：原 JSON 汇总、旧 Markdown、修正后 V1R1 Markdown及展示修正说明；旧错误未抹去。
- archive-binding/：完整实际 Library 包的真实保存与本地身份验证回执。
- raw-parts/、RAW_PARTS_MANIFEST_V1.json：完整原输出 JSONL 的16片及展开输入 JSONL 的3片，每片至多196608字节；只按字节切割，不要求片尾为完整行。

## 无科学调用的核验

在本目录运行 python3 -I -B assemble_raw_originals_v1.py，仅重组内存中的原字节并检查每片/全件SHA，不导入或调用候选/参考。
可增加 --output-dir 指定一个不存在的新目录，create-only写出两份完整原JSONL；原字节与历史原件完全相同。这是档案核验，不是第二次资格执行。
原冻结执行argv含当时绝对路径及唯一输出namespace，仅作为历史证据，不应直接重放。任何未来独立重现实验需新明确的输入/输出绑定与资源计划。

## 实际结论与边界

唯一V1：child和监督器实际exit0；21420网格+642诊断=22062转移，12 ratio、42预期拒绝；22062 codec、44124基线风险比较、13644有条件宽界检查。
20814次确定Bayes动作，1248次保留基线；128次完整[0,1]区间。有限设计的不加权平均宽度约0.02476018050852016475，不是自然分布效果。
两条h=0长段反向诊断的真实q为1/4与3/4，但区间接近全域且回退；这没有违反包含。
声明生成律、已知固定p/h、uniform初始或外部证实包含的恢复状态仍是前提。baseline须同一信息集可测或条件独立随机化。loads不认证历史。
本结果不证明真实参数覆盖、自然任务效果、Owner/native接线或B05通过。

完整历史包仍在Library：
Markov_Q30_First_Actual_Qualification_Complete_Originals_V1.zip
libfile_fde3_f-e1219f7697d0819182383ee6bfc4cf6a_8da960a3c0b48191a74898256d846263
35成员，627976字节，SHA256 b37e1842e9565feaa7727212b57366bf7b1a4f0428e71beeccbbbfcf295488e8。
