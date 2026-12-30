# 仅供后续复演的无 future 导入版本

实际投影由原 `build_projections.py` 执行，其 SHA 为 `cd9e7c887c4e2c21c98bb277ec01f48c5e7900e36fcd526b23e8ea7ecf976b4c`。原源码、RESULT、25 件源/输出清单及全部投影字节均未改变，也没有重跑。

另附 `build_projections_replay_no_future.py`：只删除原源码中的一行 `from __future__ import annotations`，其余源码字节不变。它从未执行。对原 AST 仅删除该 import，并忽略位置属性后，两份程序的剩余 AST 完全相等；实际比较与两个源码身份记录在 `REPLAY_NO_FUTURE_SOURCE_COMPARISON.json`。

这一核对限于剩余程序主体，不声称全部 Python 语义完全相同：注解元数据会由延迟字符串变成实际类型对象。本程序未读取或解释函数注解，因此该差别不介入已声明的文件投影逻辑。复演脚本本身的源码摘要不同，新增文件也会改变目录清单，所以不能预称新旧完整输出或 manifest 字节相同。

如果将来独立复演，必须使用单独、尚无 outputs 的目录和同身份原件，重新记录新源码及输出身份。不得清空本目录原 outputs 来重复执行，也不得将新脚本身份追认给已经完成的原投影。此补充件由最终归档外层清单另行绑定，不修改原 `MANIFEST.json`。
