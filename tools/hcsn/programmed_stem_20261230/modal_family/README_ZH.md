# 一次答案生成四轨符号、英语拼字与整词读音

[可离线问答和改名的单页](../web_desk/README_ZH.md)另有一套浏览器可执行移植。本目录核对原 Python 和 HIA 进程。模型直接根据合成事实推理，不从回放记录读答案。实物输出含矢量字形、笔迹、8 kHz 机器音码和触觉序列。另两路为英语字母和短语合成。未驱动设备，也未采集任何人声。

## 直接填写与分化

[update.py](update.py) 为八个新增字形指定笔划、控制位和奇偶校验，使用 [两事件编译器](../stem_capacity/README_ZH.md) 逐列修改既有 F32 输出权重。80 次局部写入，1,600 个系数改变，6,288 个字节不同。全部 25,600 个分数的符号与指定值一致，其余 120 列逐字节保留，逆操作恢复起始权重。可表达 108 个字符，单条最多 40 个字符，超过或无法编码时拒绝媒体输出。该版本不含浏览器版新增的帧首尾状态标记。

[5,604 问对照](GRADE.json) 使用 [已测文本头](../fact_port/README_ZH.md) 的实体扩展版。父版四轨输出 2,596 条，其中 2,363 对、233 错。子版保留这批输出，逐条组合摘要相同，另输出 174 条，其中 167 对、7 错。三条超长名称均错。总计 2,530 对、240 错，2,834 条无名称。字符表由观察到的缺口决定，属于已见面板。编码能让错误答案传得更远。没有由此提高问答模型的正确率。复核依赖原始输入时，按 fact_port 先生成相同问题流及 c 版追踪，再将 c 版打包传给 survey.py 及 assess.py。这里保留原先封存的结果，环境重建后不把八例重跑称为再跑完整面板。

## 组合进程的独立回读

[STAGE.json](STAGE.json) 使用较小的合成图 guard.weights.json。打包 209 件共 2,003,651 字节，清单按内容核对。[test_concert.py](test_concert.py) 从工作区中断前的测试顺序和摘要重建，**没有恢复旧测试脚本的完整源文件**。在恢复的环境上，两个新进程重跑 24 个请求的各项统计、调用摘要与输出均相同。原会话保留的八例完整载荷摘要与重建值也相同。原测试的进程内状态没有随重建恢复。

|检查|实测|
|---|---|
|问答|五条有候选，一条缺证，子版改名和撤回各一条|
|全部请求|24 次，含 8 个完整载荷与 8 个目录摘要逐对核对|
|拼字与短语|9 份 WAV，共 810,284 字节。中文没有英语读音|
|完整记录|1,546,037 字节，SHA-256 见 [CONCERT.json](CONCERT.json)|
|回滚|子版改写后旧版本请求被拒，双撤回恢复根摘要，序号增为 4，父版不变|

当前例子是有意构造的功能检查。人耳可辨性、任意姓名、跨通道独立性都没有由此证实。另见 [整词识别对照](../modal_words/README_ZH.md)。

## 重建

在上一级目录执行。使用 NumPy 与原生 HIA 依赖，DEPS 按 [固定版本](../action_native/DEPENDENCIES.json) 的 deployed 字段布置。HEPTA_REPO_ROOT 应指向含 seed/LOCK.json 所列三个根路径的仓库目录。使用未关闭断言的 Python 3.12。本次重建在单线程 OpenBLAS、NumPy 2.3.5 上通过。

~~~bash
set -eo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
w=$(mktemp -d)
root="$PWD"
python3 -IB modal_family/update.py
python3 -IB modal_family/stage.py "$w/live" "$DEPS" fact_port/guard.weights.json | cmp - modal_family/STAGE.json
(
  cd "$w/live"
  python3 -IB "$root/modal_family/test_house.py" e9125f85a5cb03d66be634afcf169c990a112ceefd2df8b5f86d7c8fc576dc01 | cmp - "$root/modal_family/HOUSE.json"
  python3 -IB "$root/modal_family/test_concert.py" "$w/records.json" | cmp - "$root/modal_family/CONCERT.json"
)
~~~
