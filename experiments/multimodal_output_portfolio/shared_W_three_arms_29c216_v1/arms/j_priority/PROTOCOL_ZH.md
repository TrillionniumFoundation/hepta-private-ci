> 本修版仅适配 V5 F/R 执行身份与新 namespace；准备仍是 V4 的真实成功原件。本轮没有新候选/模型/词核/目标/H执行。数学、费用、步长、资源与原质量门不变。旧来源及证明里的部署说明属于其历史版本，当前接线以 `V5_ADAPTATION_ZH.md` 和新模板为准。

# 固定新profile与一次候选

状态 SOURCE_ONLY_NOT_EXECUTED。root独占所有actual；作者未调用候选、词核、QP、模型、H或refs。

## 1. 历史同字小词资格（本修版不重跑）

入口 `source/run_word_qualification.py --source-sha <whole MF> --output <new absolute path>`。
key `ndu-shared-projection-jpriority-words-29c21622-v1`；使用标准库，无NumPy、Torch、QP、真实owner/targets/native。
固定7组、11请求、7成功返回、4预期拒绝、18检查；每案先保留完整请求/返回或异常，再检查。没有成功预测或自动修案。

| 组 | 固定意义 |
|---|---|
| W01 | 正负normal、半格nearest/even、正负零 |
| W02 | 最小subnormal与2倍subnormal的精确整数缩放 |
| W03 | ±最大有限F64，k=1024无需构造浮点scale |
| W04 | 五个二维整数代理的独立手列完整Gram、30乘积 |
| W05 | 实际F32落点造成J负斜率，完整原词精确拒绝 |
| W06 | 实际F32 subnormal正进度与同词零步，两请求 |
| W07 | Inf、越界代理、坐标上限、缺durable ACK四拒绝 |

同字三源的小词资格已由根独立闭包实际完成；原7组不是7次独立实验。本provider修版不重跑旧key，不把三词核资格扩大成全包或模型已运行。原完整返回来源见本版附注与provenance。
work45/close15/absolute60/normal75秒，CPU40/50秒，AS256MiB，实际free64MiB；原始10MiB/ZIP_STORED12MiB硬门。
deadline在main开始安装；首次close固定min(entry+60,close_time+15)，直到stdout flush后_exit一直有效。
CPU默认软限可直接终止，硬wall/CPU/存储失败只保证已durable前缀，不承诺事后补档。

## 2. Project

独立key `ndu-shared-projection-jpriority-29c21622-v1r1-project`。
先完成原DesktopV4准备、两个新的DesktopV5 F及同V5源码R、一次same-point58b6 N2、十R，以及root完整normal/archive/typed来源准入。
既有同字纯词资格和原方向QP资格的完整实际原件可由root作为启动前验证；不能把本包AST当作这些实际结果。

固定五列顺序J/T/I/A/V；每列精确ceil幂缩放和20bit nearest/even代理；精确Gram、原四零右端QP；共同缩放；1/16一步F32；原五列×实际位移严格整数过滤。
没有任何按after结果选择的precision/方向/步长；没有随机种子或额外重试。
每个完整大返回独立保存，最终引用其真实ACK。过滤未通过不调用新projection；完整结果明确HOLD而不是数学失败或硬收益。
若通过，八Linear/八pool全部重新执行，产生两个新的cached-W票据。

## 3. Trial与不变的硬门

独立key `ndu-shared-projection-jpriority-29c21622-v1r1-trial`。project不自动派发trial。
root完整准入project实际原件后，一次新N2消费两行新embedding，旧base/kernel/11块/费用/目标定义不变。
18bundle/72payload先保存/读回，再读3份原已曝光target export，得到18个硬四评分。
八新native LIN、零VJP，全raw-log J/四gross normalized H与初始同定义词比较。
J严格大、四H各自不小才词接受；否则保留负结果，不补搜索。两开发输入不称holdout。

## 4. 总normal资源不扩大

Project沿原work2400/close600/absolute3000/normal3300秒、CPU2700/3000、AS16GiB。
Trial沿原3600/900/4500/4800秒、CPU4200/4500、AS3GiB。
所有source/环境/当前磁盘/实际可用profile由root再次核；这些硬门不是已证明足够的运行时预测。
新算法的高维整数乘积及I/O如超门，保持一次真实失败，不裁剪数据或自动延长。

源、exact inputs、normal/流、全部typed返回、原始新W、完整新输出、全图J/H、全部失败都按原完整封存合同保留。
只有明确已存在的来源进入binding；未来archive不进入其自身源哈希，root post-run admission另封。
