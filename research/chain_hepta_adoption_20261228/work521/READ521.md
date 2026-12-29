# P521　Hepta 主线变更与独立复跑

**[已验证]** [05a9d85ead43c310a1b8d1a94fd62494fc23fa22](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/05a9d85ead43c310a1b8d1a94fd62494fc23fa22) 相对 8164eda83836c46f6317760d0296d90d90bbbab9 前进 7 次提交。端点比较 33 项，32 新增，1 修改，已从上游读取合计 589,289 B。两份 ZIP 按原始归档字节计，未执行其中内容。33 项路径、Git 对象号、字节数和状态见 delta521.json。增量中包含此前工作的归档，不能重复计入新训练。

**[已验证]** 新增的 Lane D 声明一致性测试 8/8 通过。两件上游原始文件按 Git blob 重核，放入独立临时目录，在无网络、系统目录只读、无仓库外部状态的 Python 进程执行。lane521.txt 前两行为校验脚本及测试程序各自的 Git blob 与 SHA-256，随后是退出码和 unittest 标准错误输出。用同提交的干净副本在仓库根复跑

```sh
python3 -ISB scripts/test_hepta_lane_d_truth_boundary.py -v
```

**[已验证]** 两份文档登记、生成器及详细闭环检查器在两个端点逐件回读一致。P514 的 [两件索引修复](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c3878341290ff9146b5f032ae994fa83ef1a92fe) 仍针对相同版本，新增提交没有覆盖它们。P518 的 118 件文档核验仍标注原提交。

**[未解决 / 纯概念]** 截至 2026-12-29T12:19:21.147Z，两条 main push CI 都在排队。这里覆盖新增的单元测试，未重新运行整仓、全产品调用或生产升级。没有合并到主线。该分支是测试记录载体，复跑应使用上面的固定源提交。
