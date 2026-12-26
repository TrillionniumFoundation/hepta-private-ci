# 用动作约束写入原 E6

[方案](PLAN.md) · [求解器](solve.py) · [实现锁](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f672a434593f74abac72e17a76b2f1dbb111f09e) · [随后抽种](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/db85d043c2923db30a3be0570277ad69b3ef4868)

[已暴露面板](exposed.json)与[上一轮](../writeback/README.md)使用同一配置。45 个需要剪枝的环境中，等式法仍通过 16 个。只约束合法动作的顺序，循环对偶和铰链 Adam 均通过 45 个，实际少调用的环境为 37 个。135 个原始提议分别完成 1,176 字节常驻头和完整原归档的保存字、真实树及可逆性对照，零差异。常驻头依赖完全相同的只读基座，未计入外部版本、传输或授权成本。

[新面板](results.json)与此前 656 个配置及前一批 128 个配置无交叉。本轮有 49 个需要剪枝，等式法通过 10 个，排序直接解和铰链 Adam 各通过 48 个。完整档复核全部 106 个通过的提议。未通过就以原模型评价。两种排序法都在 42 个世界实际少调用。

| 独立律 | 均值 | 尾部损失 | 调用 | J |
|---|---:|---:|---:|---:|
| E6 | .088985 | 1.209282 | 3.693400 | −.250270 |
| 等式法 | .092588 | 1.202837 | 3.464885 | −.242770 |
| 循环对偶 | .095939 | 1.190607 | 3.286547 | −.234579 |
| 铰链 Adam | .095926 | 1.190726 | 3.289740 | −.234653 |
| 固定终止头目标表 | .095941 | 1.190593 | 3.286469 | −.234572 |
| 自由剪枝表 | .096371 | 1.190593 | 3.263031 | −.233908 |

主项相对等式法的 J 增量，拟合律和独立律的 4,000 次配对重抽 95% 区间分别为 [.00453,.01222] 和 [.00455,.01206]，两项均通过。相对铰链 Adam 的区间都跨零。循环对偶只有 17 个达到完整数值裕量，48 个达到至少一半。预算不可能见证为零。失败原因待[更精确的求解器](../active/PLAN.md)验证。因只改变确定的子树，正收益来自剪掉无需观察的步骤，还没有跨世界共享一个修改。

[开发时钟](exposed_time.json)和[新面板时钟](timing.json)均以进程 CPU 计。新面板设计与比较平面合计 .542 秒，循环对偶求解、常驻载入及树检查 .378 秒，铰链 Adam 对应为 .614 秒。实际完整归档另耗 15.484 和 15.794 秒。全图验证 41.318 秒。若只要执行剪枝，目标表早在求解前就可用，不能把求解器快慢当成对表执行或整个模型预训练的提速。

按[前轮](../writeback/README.md)的路径和线程配置运行。两个输出目录均应事先不存在。

```sh
python -B -m budget159.order.study "$V147" "$E6_SRC" "$V2_PATH" "$E6_CHECKPOINT" "$OLD" --exposed
python -B -m budget159.order.study "$V147" "$E6_SRC" "$V2_PATH" "$E6_CHECKPOINT" "$OUT"
cmp "$OLD/results.json" budget159/order/exposed.json
cmp "$OUT/results.json" budget159/order/results.json
python -B -m unittest budget159.order.test_order budget159.order.test_results
```
