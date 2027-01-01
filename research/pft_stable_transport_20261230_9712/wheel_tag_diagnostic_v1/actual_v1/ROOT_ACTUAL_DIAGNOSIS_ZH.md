# 固定 wheel 标签差异：实际诊断已完成

Actions run 53127314397 / job164515751799 / commit144034f105c9f410c617544a280fd8ebdba9372f 成功。一次 HTTP open 返回完整 pydantic-core 2.41.5 wheel，2,073,164 B，SHA-256 406bf18d345822d6c21366031003612b9c77b3e29ffdb0f612367352aab7d586，与 Native88 原锁一致。没有安装或执行 wheel 代码，没有模型加载、forward 或重试。

原始 WHEEL 为129 B，SHA-256 ed5c345919ed992bdefe25ebfeb439140cf7691b477ae8def52ee367d40956a2，其中包含：

```
Tag: cp313-cp313-manylinux_2_17_x86_64.manylinux2014_x86_64
```

旧检查将文件名展开为两个独立标签，却将这条 metadata 标签作为一个字符串。实际旧比较为 false。差异来自压缩集合写法；两个平台均必须保留，不应通过删除其中一个平台、忽略 ABI 或仅检查当前主机兼容性使检查通过。

V4 采用同一锁定 packaging25.0 的 parse_tag 对文件名和 metadata 两侧展开，比较完整集合相等。额外约束三轴、字符集合、每轴词数、笛卡尔展开规模和总集合规模。保存原始 WHEEL 文本、原始 Tag、两侧展开集合及完整 SHA 后再判定。12 项新控制覆盖相等展开、三个轴变化、缺失平台、无效语法与展开上界；它们在 V4 的 B 阶段实际执行，当前诊断没有冒充执行这些控制。

官方依据为 https://packaging.pypa.io/en/stable/tags.html 和 https://packaging.python.org/en/latest/specifications/binary-distribution-format/ 。wheel 规范说明 metadata 的标签通常应展开；本次锁定实际 wheel 使用压缩标签，修正明确接受其有限集合语义，同时保留这种原始表示事实，并未断言该 wheel 满足每一条格式生成建议。

本次标准库诊断实际 Python 为3.12.3，与科学实验指定的3.13.18分开。最终记录写出前，自身 CPU 为0.063703秒，wall0.073389370秒，峰值RSS24444KiB；完整Action成本未知。原始ZIP为2,083,783 B、SHA-256 cc0c6dff30ac6a2ba57783dfd490b6d49d16ef32d70b69208537afddb15f5884，含4个完整成员：wheel、WHEEL、METADATA、RESULT。Root已下载完整原ZIP，读取全部成员并核对CRC、长度、哈希及固定源/锁前后相等。完整wheel仅保留为不执行的来源材料。
