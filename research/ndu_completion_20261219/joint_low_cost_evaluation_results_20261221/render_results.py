"""Render retained summaries only; no inference, scoring or selection."""


def f(value):
    return "—" if value is None else format(value, ".12g")


def table(headers, rows):
    return "\n| " + " | ".join(headers) + " |\n| " + " | ".join("---" for _ in headers) + " |\n" + "".join(
        "| " + " | ".join(str(value) for value in row) + " |\n" for row in rows) + "\n"


def report(summary):
    primary = summary["pooled_comparisons"]
    lookup = {(row["mode"], row["comparator"]): row for row in primary}
    delta = lambda mode, comparator, metric="utility": lookup[(mode, comparator)]["metrics"][metric]["mean"]
    negative_seed = next(row for row in summary["all_comparisons"]
                         if row["seed"] == 1103 and row["mode"] == "stochastic" and row["comparator"] == "generator_only")
    parts = ["# 联合 θ/φ 训练与固定验证结果\n",
        "本轮完成真实生成器θ与控制器φ联合优化及完整验证。随机训练目标与贪心部署的结果不同，联合更新没有在所有模式、seed或对照上占优。\n",
        f"joint相对generator_only的随机完整期望ΔJ为 **{f(delta('stochastic','generator_only'))}**，ΔG为{f(delta('stochastic','generator_only','quality'))}；greedy完整期望ΔJ为 **{f(delta('greedy','generator_only'))}**。"
        f"actual相对actor_only与initial_dynamic的ΔJ分别为 **{f(delta('actual','actor_only'))}**、**{f(delta('actual','initial_dynamic'))}**。"
        f"seed 1103的joint−generator_only随机ΔJ为 **{f(negative_seed['metrics']['utility']['mean'])}**，这些负值全部保留。\n",
        "## 实际执行与固定比较\n",
        "三个固定seed×四训练臂，共12次fit、每次600步，总计7200次优化更新，训练集1078行。同seed四臂共享初始参数：actor_only只训练φ，generator_only只训练θ，joint训练两者，static_T按固定T路线训练可达生成器参数。generator_only仍可经θ改变公开特征和actor动作分布；相同步数也不等于相同计算量。\n",
        "每seed评估initial_dynamic、actor_only、generator_only、joint、训练后的static_T与initial_static_T，共18策略。stochastic/greedy是完整概率律的期望；actual是实际逐条生成的样本。actual的actor对概率取首argmax，文本token仍随机抽样。静态策略的fixed期望与actual样本分别保留。\n",
        "评估覆盖既有359条开发验证输入、108个law批、6462条实际路径和48组逐输入评分。验证集此前已用，不是新holdout；没有据其选择checkpoint、seed或模式。\n",
        "G=文本数字正确指示×(1−前景加权MSE)，J=G−5×10⁻⁶×Linear MAC。动态STOP/T/TI/I/IT计6080/9568/14496/11296/14496 MAC，静态T为8992。这里只是微型数字文本与8×8图像生成研究；Linear计数不包含所有机器工作。\n",
        "## 全部12个pooled主比较\n",
        "先对同一input ID分别平均三个seed，再配对相减；期望模式对static fixed，actual对static actual。Δ为joint减对照，ΔJ正表示更高效用。符号按保存F64严格分类，判零阈值0。CSV保留完整float repr；本文表格显示12位有效数字。\n"]
    parts.append(table(["模式", "对照", "对照模式", "ΔJ", "ΔG", "ΔMAC", "ΔJ正/负/零"], [
        [row["mode"], row["comparator"], row["comparator_mode"], f(row["metrics"]["utility"]["mean"]),
         f(row["metrics"]["quality"]["mean"]), f(row["metrics"]["macs"]["mean"]),
         "/".join(str(row["metrics"]["utility"][key]) for key in ("positive", "negative", "zero"))] for row in primary]))
    parts += ["## 全部16个pooled策略/模式\n", table(
        ["策略", "模式", "J", "G", "MAC", "文本准确率", "前景MSE"],
        [[row["policy"], row["mode"], *[f(row[k]) for k in ("utility", "quality", "macs", "text_accuracy", "foreground_mse")]]
         for row in summary["pooled_policies"]])]
    parts += ["## 训练计算与训练/验证差距\n",
        "以下是已保存fit记录，wall范围包含初始评分、更新、保存和最终评分，不含fit设置。CPU与wall分别保留，不能据等步数声称等计算。\n",
        table(["seed/训练臂", "初始train J", "最终train J", "最终val J", "train−val J", "wall s", "CPU s", "训练/改变张量"], [
            [f"{row['seed']}/{row['training_arm']}",
             f(summary["training_fits"][f"{row['seed']}_{row['training_arm']}"]["initial_training"]["utility"]),
             f(row["training"]["utility"]), f(row["validation"]["utility"]), f(row["train_minus_validation"]["utility"]),
             f(summary["training_fits"][f"{row['seed']}_{row['training_arm']}"]["wall_seconds"]),
             f(summary["training_fits"][f"{row['seed']}_{row['training_arm']}"]["cpu_seconds"]),
             str(len(summary["training_fits"][f"{row['seed']}_{row['training_arm']}"]["trainable_parameters"])) + "/" +
             str(len(summary["training_fits"][f"{row['seed']}_{row['training_arm']}"]["changed_parameters"]))]
            for row in summary["train_validation_gaps"] if row["stage"] == "final"])]
    parts += ["## 十类诊断：全部主比较均保留\n",
        "每个表都保留十类的均值与逐输入ΔJ正/负/零数量。较低MSE/MAC与较高G/J/准确率的方向不同；全部五指标均值、极值与符号详见paired_classes.csv。\n"]
    for pair in primary:
        rows = [row for row in summary["pooled_classes"] if row["mode"] == pair["mode"] and row["comparator"] == pair["comparator"]]
        parts += [f"### {pair['mode']}：joint − {pair['comparator']} ({pair['comparator_mode']})\n",
            table(["数字", "n", "ΔJ", "ΔG", "ΔMAC", "ΔJ正", "ΔJ负", "ΔJ零"], [
                [row["digit"], row["metrics"]["utility"]["n"], f(row["metrics"]["utility"]["mean"]),
                 f(row["metrics"]["quality"]["mean"]), f(row["metrics"]["macs"]["mean"]),
                 *[row["metrics"]["utility"][key] for key in ("positive", "negative", "zero")]] for row in rows])]
    audit = summary["saved_audit"]
    parts += ["## 完整性与解释边界\n",
        f"训练、导出、评分及保存工件审计均有实际退出0。保存工件审计记录{audit['assertions']:,}项检查，核对全部18策略、108批、6462路径与48组数组，包含{audit['linear_calls']:,}次保存Linear调用和{audit['actor_decisions']:,}次actor决策。该审计由评分器作者另行实现，不是作者身份独立审计；源码另经其他审阅者静态核对。真实退出与原完整manifest均随本交付提供。\n",
        f"导出main耗时{f(summary['timing']['export_main_seconds'])}秒，评分main耗时{f(summary['timing']['score_main_seconds'])}秒；导出包含整树生成、坐标核对、真实路径、比较和持久化，不能当作单请求推理延迟benchmark。审计main耗时{f(audit['main_elapsed_seconds'])}秒也只是保存工件复核。\n",
        "本次θ/φ更新后的参数没有被旧18份HIA actor资格覆盖。本评估使用冻结NumPy F64参考；不能把旧HIA结果转移为新模型原生部署、速度或全域动作等同的证明。随机期望的小幅改善没有消除greedy、actual或单seed负结果，也不证明一般递归NDU、训练global optimal或四自然模态能力。\n",
        "## 完整文件与固定来源\n",
        "policies.csv含64行；classes.csv含640行；pairs.csv含240行（48比较×5指标）；paired_classes.csv含2400行；train_validation_gaps.csv含72行。所有CSV用float repr，无删负值；SUMMARY.json保留完整主比较、十类和训练摘要。原始逐输入数组与完整JSON继续保留于封存工件，后续统一归档。\n",
        "训练源：[ecbb793d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ecbb793d13f54ffd9f432f40f889abe613f8a0e5/research/ndu_completion_20261219/joint_low_cost_training_20261221)。评估源：[897d7ff6](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/897d7ff62f206a54ffb616fa532b34701c9eb75c/research/ndu_completion_20261219/joint_low_cost_evaluation_20261221)。保存结果审计源：[8d7ffc83](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8d7ffc831542b67def8a910d3e992775337c42b4/research/ndu_completion_20261219/joint_low_cost_evaluation_saved_audit_20261221)。完整审计投影在相邻saved_audit_results_20261221目录。\n"]
    return "\n".join(parts)
