# ABCD 的两阶段读入与拒绝规则

采用 Chen 等（NAACL 2021）的 [Action-Based Conversations Dataset](https://aclanthology.org/2021.naacl-main.239/)，[官方仓库快照](https://github.com/asappresearch/abcd/tree/6b8700ce67c6b37b062dd7a60abc76d7ef832a97)中 data/abcd_v1.1.json.gz，36,985,084 字节，Git 对象 c6fecb3aed30309ca3456ed93a0a19c98cade1a4。研究目标是跨语料预测后续用户发言段数，与论文原始任务分开。仅发布统计计数和程序，省去文本、对话标识和内部标签。固定依据为官方元数据和结构说明，尚未使用真实语料进行评分。

## 预先规定的输入

* 首次调用只给出 train 和 dev。三组位于同一文件，必须先对整个文件校验、解压并扫描 JSON 结构。首阶段不对 test 数组作 JSON 解码，不提取文本、计数或标签。第二阶段在独立提交开发计数、预测文件和摘要之后启动。它重新核对训练和审查表的承诺值，再统计 test。使用同一来源和时序，保留失败记录。若上游格式与说明不符，先公布格式修正，再恢复。
* 只取 original 中按原顺序出现的 agent 和 customer。每一条 agent 发言预测后续是否至少有一段和三段用户发言，连续 customer 算一段。删除 action，不用任务、意图、真实动作、对话长度或未来文本作为特征。沿用 [64 地址投影](star_source.py)且不更改词表。它会混淆否定和肯定的完成提示，得分不能表示语义理解。
* 在各官方集合内按 UTF-8 的 SHA256("hcsn-abcd-v1\t"+str(convo_id)+"\n") 升序，式中转义代表一个制表符和一个换行。训练取最多 5,632 段，前两批各 512，余下按比例向下取整分成七窗。dev 均分，奇数时后半多一段。test 为一组。完整面板使用全部位置，distinct 面板放弃与已使用训练、开发及先前测试记录完全相同的角色文本整段。未使用的训练后缀不参与。各集合识别号不得交叠。
* [早期评分器](abc_score_zh.md)保留。有两种合成边界需要修正，一种使 Q32 舍入为零，另一种令相同似然的九位浮点结果不等。在真实数据首次使用前固定 [修订评分器](abc_clipped_zh.md)，只把通过九位报告判据且精确似然严格改善的结果计为 NLL 胜利。Brier 用整数，十箱 ECE 和错数不得上升。只允许从 fixed8 向 adaptive 的开发双窗约束候选 U 作为主方案，还须同时接受相对 carry 的审查。若完全不动、回退或空分母则判失败。在 test 的 full 与 distinct 上，近远两期都应同时优于 fixed8 及 carry。另报对原 adaptive 的结果，不用其他方案替代失败主案。
* 计数上限按既有 65,536 个事件检验。超过时只能作统计试验。若容量允许，还须另作真实物理写入和回读，才能记为实体进展。即使此次通过也不表示通用模型、真实服务或 RSI 上线资格。

```sh
python3 -IB abc_synthetic.py > "$OUT/abc_synthetic.json"
node abc_clipped.cjs plan "$OUT/abc_synthetic.json" > "$OUT/synthetic_plan.json"
python3 -IB abc_source.py "$GZIP" plan > "$OUT/abc_fit.json"
node abc_clipped.cjs plan "$OUT/abc_fit.json" > "$OUT/abc_fit_plan.json"
sha256sum "$OUT/abc_fit.json" "$OUT/abc_fit_plan.json"
```

提交后以固定的两个摘要执行第二阶段。

```sh
python3 -IB abc_source.py "$GZIP" test "$FIT_DIGEST" > "$OUT/abc_test.json"
node abc_clipped.cjs score "$OUT/abc_fit_plan.json" "$OUT/abc_test.json" "$PLAN_DIGEST"
```
