# AndroidControl 第一次跨来源回放

[协议与实现](ANDROID_PROTOCOL_ZH.md)在读取 1 至 5 号分片前已提交至 [c34a914](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c34a91408448e8e860c4bde70c8b03a419a3b7c4)。每片取头 64 MiB，独立子进程一次只接收一个观察，先写五份完整提案，封存后统一评分。共 95 条演示、547 步，未执行手机动作。逐片输入与输出摘要见[结果](android_results.json)。

| 读出 | 正确步数 | 错误提案 | 无提案 | 10% 容差正确 | 逐步全对的演示 |
|---|---:|---:|---:|---:|---:|
| 0.1B 提取 | 307 | 158 | 82 | 326 | 13 |
| 相同特征的直接整数权重 | 307 | 158 | 82 | 326 | 13 |
| 词集合交并比 | 283 | 234 | 30 | 302 | 12 |
| 首个可点项 | 139 | 408 | 0 | 141 | 6 |

提取版与直接权重的 547 组输出全部一致。与词集合相比，新增 31 步正确，损失 7 步。按演示算，仅提取版正确的有两条，仅词集合正确的有一条。这个差距不足以认定跨应用存在稳定优势。选择首个控件在动作**类别**上答对 492 步，远高于其坐标也正确的联合结果，显示只报动作类别会掩盖大量误点。

提取版的点击为 183/336，长按 2/4，输入 21/43，返回 19/22，打开应用 35/39，滚动 41/66，等待 6/37。较大损失来自控件定位与等待。所有臂采用同一个动词和参数解析器，不能将非坐标动作成绩归给读出。给定下一步的人工指令和正确轨迹上的屏幕，也没有检验规划、执行后纠错或授权。后续调试允许查看这些分片的聚合错误，其结果只作为开发证据。

## 复算

在仓库根执行。vm 为固定 HIA 源目录，以 hia-vm-sources.sha256 核对。请使用只允许当前用户访问的临时目录，逐步提案和源记录不应发布。数据源有变动时须检查各文件内容摘要。

~~~bash
umask 077
work=$(mktemp -d)
src=tools/hcsn/grounded_stem_20261230
for i in 1 2 3 4 5
do
  url=$(printf 'https://storage.googleapis.com/gresearch/android_control/android_control-%05d-of-00020' "$i")
  curl --proto '=https' -fsSL --range 0-67108863 --max-filesize 67108864 "$url" -o "$work/test$i.part" || exit 1
done
PYTHONPATH="$PWD/$src:$vm:$PWD" python -B -m tools.hcsn.grounded_stem_20261230.android_panel test "$work" "$work/sealed" "$vm" > "$work/scores.json"
cmp "$work/scores.json" "$src/android_results.json"
~~~

读取时使用 [CRC 和截断检查](android_control_records.md)。五片 HTTP 响应的 generation 按顺序为 1717537500637737、1717537877247114、1717538172092003、1717538447138615、1717538744465503。没有官方排行榜可比性。
