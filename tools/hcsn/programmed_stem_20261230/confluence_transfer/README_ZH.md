# 第四来源的联合镜像检验

本目录提供[预登记方案](PLAN_ZH.md)、离线执行器和[自造输入的验收记录](SYNTHETIC.json)。封存时未获取、查看或运行真实 GSM8K 题目与答案。正式成绩须另行记录。脚本不包含下载、联网、训练、更新模型或提交代码的操作。

## 已实际验证

对两个 24 层物理前向产生的 F32 分数分别核对了 688,128 个位，最小绝对间距均为 0.94530189。两版共 13 位不同，其中 12 位改写六个互斥操作，一位位于独立事实区。分数文件来自上游已运行的稠密前向。这里仅验证存档并消费物理读出。

用 11 条全新手写模板覆盖全部六个地址、无计划、动作停止、禁用多步、数值不可表和数值屏蔽。额外重复其中一条，将总数补至 1,319，专门测试固定分母、数据交接与拒绝逻辑。这些重复记录没有独立样本意义。将自造原文件移开后，另起推理进程只读投影题面和原有参数，预测和动作流逐字节重现。另有 15 项故意错误遭到拒绝。给定预登记外部摘要的前提下，替换来源、篡改预测、换父子镜像等会被发现。

合成回放的净分增加 4，却有一条旧正确变成错误。自造题说房间新增 5 枚邮票后有 23 枚，问起初有多少。地址 (5,5) 由取差切为相加，答案从 18 变为 28。整批配对净差的最坏均值为 −2499/1350656，严格编辑门拒绝。这是针对已知改变构造的反例，不能推断第四库的受损比例。

## 复现

依赖相邻 [confluence](../confluence/)、[story_frames](../story_frames/) 和 [frames_transfer](../frames_transfer/) 的锁定文件，Python 3.12、NumPy 2.3.5、Linux x86-64 及 [原 HIA Q24 算子](../hia_theta.py)。若根据目录无法查到已经固定的算子，可以设置 HEPTA_REPO_ROOT 为含该工件的原仓根。所有命令在本目录执行。WORK 指向已有实验数据根。自检只从其 confluence 子目录读 decoded.u8、child.u8、logits.f32、child.f32，不需要旧题库或第四库。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
sha256sum -c SHA256SUMS
sha256sum -c LOCK.sha256
python3 -IB simulate.py "$WORK/confluence" | cmp - SYNTHETIC.json
```

[LOCK.sha256](LOCK.sha256) 锁定方案、五份程序及 45 份依赖，其 SHA-256 为 `c1f3494d90cab4a7670a9b62e761c80e6ed8bf6f7bfcd7496737b3b8407817a4`。SHA256SUMS 另含说明、自检结果和该项清单。自检程序使用本目录内随机临时目录，结束自动清除。

## 正式执行顺序

首次获取数据前先按方案登记程序锁、上游版本与来源。下列变量须从独立核对的记录提供。RAW 指向原方的普通 test.jsonl。REV 为固定提交的 40 位十六进制版本名。EXPECTED 为该路径的固定 Git blob 标识或独立核对的原始字节 SHA-256。程序校验字节身份，离线时无法自行证明版本与路径的绑定。OUT 须是未存在的私有输出目录。

```sh
python3 -IB gateway.py "$RAW" "$REV" "$EXPECTED" "$OUT"
python3 -IB infer.py "$WORK/confluence" "$OUT"
sha256sum "$OUT/SEALED.json"
```

INPUT.json 记录来源和投影，questions.json 只有题面。推理端只接受权重目录和 OUT，events.json 含逐题记录，不公开。推理程序在标准输出中返回 sha256，其值应与 SEALED.json 原字节摘要一致。须将该值保存在 OUT 以外，独立登记后才可作为 SEAL 提供给评分端。不要在评分时重新从可改写的本地文件推定外部承诺。

```sh
python3 -IB score.py "$WORK" "$RAW" "$OUT" "$SEAL"
```

评分需 WORK 内已锁定的三份旧数据 sv/SVAMP.json、revise/ASDiv.xml、frames/aggregate.json，仅用于近邻标记。RESULTS.json 为统计汇总。先看 primary.absolute 中父子各自能否达到正净分和 15% 作答率，再看 primary.strict 是否严格保留并改善。combined 要求三个判断都通过。panels.all 是主分母，其中 metrics 是端到端分数，paired 是配对损益，exposure 区分计划触及、实际改用动作与最终输出变化。diagnostic 和去近邻子集不参加主判定。不存在单独挑选胜者的分支。

若需重放，使用新的 OUT 重做前两步，检验预测摘要与已登记值一致。不得覆盖原批。程序不提供防恶意篡改的外部可信根或保密运行环境。