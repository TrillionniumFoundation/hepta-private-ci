# 用自己的 Qt 窗口截图驱动 Calc 选区

## 结论

真实 LibreOffice Calc 引擎在新建的私有会话内编辑了 24 个工作簿。Qt 的 offscreen 平台在独立进程中创建窗口。控制器只抓取这个窗口的屏幕像素，根据像素确定点击位置、是否漏收和撤销是否到位。未连接用户显示器、已有桌面会话、设备、文件或账号。未使用全局桌面截图或跨进程输入注入。这里的界面是自建的 Calc 宿主，不能推断已经具备控制普通桌面或手机的能力。

| 统计项 | 结果 |
|---|---:|
| TRAIN 表，A 与 B 各 12 | 24 |
| Qt 自有窗口屏幕帧 | 607 |
| g6 首次勾选 | 177 格 |
| 切换至 typed 后的选区 | 256 格 |
| 两版间增删的标记 | 167 个 |
| 实际写入单元格的编辑 | 344 次 |
| 通过可见按钮发起的原生撤回 | 167 次 |
| 完整复原 | 24/24 |
| 三种状态的独立重开核验 | 72/72 |
| 首次漏收后的重新观测并补做 | 24/24 |
| 遮挡下未发出动作 | 24/24 |

两次完整执行分别为 15.369 和 15.770 秒，均观察到 607 帧，计数一致。耗时包括取样、构建、启动、实际输入事件、渲染、保存和复查，未计预先执行的模型推理和单独语义评分。

## 输入和可见范围

使用此前按表内容 SHA256 分出的 A、B 两组 TRAIN，每组 346 张表。ui_cases.py 对固定来源和两个预测文件验证完整摘要。按新的公开固定盐对表与已见问句前缀排序。每组先取前八个不同表作为常规样本，随后在未使用表中补三个两臂都非空且不同的样本和一个两臂中仅一方为空的样本。这是确定性伪随机排序，表被选中概率不一定相等。未用参考决定样本。

实际交接的是题面展示文字、表格维度、两版已有模型给出的目标坐标。模型使用原表文本做过推理。图像控制器没有从像素重新理解英语或 OCR 整表。工作簿的原单元格文字旁插入可编辑的数字标志列。隐藏数字零，数字一代表选中。全部原表内容显式作文本，题面按纯文本展示，不执行其中的表达式、链接或脚本。标志只表达应用选区，不改写原内容。较长文本在视口内可能截断，最终按保存文件逐字核对。

## 反馈路径和对照

1. 在独立配置下，LibreOfficeKit 为自己的文档绘制真实 Calc 瓦片。Qt 显示该结果及题面、撤销按钮。屏幕观测来自 QScreen.grabWindow，限定当前 offscreen 会话内自己的窗口 ID。
2. 两种标志底色、空白边距、行高和列宽由固定种子生成。不把坐标布局传给识别函数。根据底色投影定位标志列和行带，按深色数字笔划判别当前集合。给定集合和目标的对称差决定下一次编辑。网格不完整则不动作。
3. 由 QtTest 在自有窗口中按观测位置发送真实鼠标和键盘事件。宿主把这些事件转给 LibreOfficeKit 的 postMouseEvent 和 postKeyEvent。每次动作后重新绘制、截图，要求标志变化精确等于当前目标。每例故意丢弃第一组输入，重新截图确认未变化才补做。这个故障已知完全未生效，不覆盖外部系统结果不明的写入。
4. 撤销按钮在截图中按色块定位。按钮触发 Calc 的 .uno:Undo API。此处区分按钮视觉定位与底层 API 调用。以逐步截图确认逆序撤销，最终要求整个 Calc 视图区与切换前逐像素一致。无变更的 12 例保持原态，无多余撤销。
5. 三个快照均由 Calc 自行另存。进程结束后 openpyxl 独立重开全部文件。对每个标志和原文本作核对，拒绝任何新增公式、活动对象和外链。原始截图、题面、坐标和工作簿均未打包。
6. 固定坐标的离线对照没有调用鼠标。按预设固定间隔估计的点击位置仅 108/344 落入截图中相应标志的有效色块边界，4/24 个工作簿的全部目标均在边界内。这是几何命中诊断，不能等同固定坐标真的执行了 344 次。

## 单独评分

目标坐标传递完整不能保证答案正确。在 ui_receipt.json 完成后，ui_score.py 才只读已有 TRAIN 参考。固定抽取的 16 问中，g6 正确 7 问，typed 正确 9 问，A 为 4 对 4，B 为 3 对 5。另加的 6 个差异例为 0 对 1，2 个空选差异例均错。24 例合看仍有 14 例两臂都错。后八例刻意选择了差异，不与常规样本混作无偏考核。没有读取原压缩包或任何开发测试文件。

## 复算

以下命令在本目录执行。若目录结构不同，换成相应的本地训练投影和冻结预测。默认 Python 需安装 xlsxwriter 与 openpyxl，/usr/bin/python3 需安装 PyQt5、QtTest 和 NumPy。脚本只支持当前 LibreOfficeKit ABI 及原程序布局，未更改任何系统配置。第一条演示命令会在新的独立目录中只保存手写合成例的三个界面图。正式执行不保存截图。

```sh
sha256sum -c LOCK
python3 -I -B ui_run.py demo NEW_SYNTHETIC_DIRECTORY
python3 -I -B ui_run.py ../../../train1/input.jsonl ../../../panel1/g6.jsonl ../../../variant1/typed.jsonl
python3 -I -B ui_score.py ../../../train1/input.jsonl ../../../panel1/g6.jsonl ../../../variant1/typed.jsonl ../../../train1/key.jsonl ui_receipt.json
```

实际环境的 PyQt5 为 5.15.11，Qt 为 5.15.15。libsofficeapp.so 的 SHA256 为 1a26a77a054c57e2fef3db9b22d16a328563fe0e37f8d2127d57bb1513a540e5。运行时使用已安装应用公开的 C 入口。接口声明查自 LibreOffice/core 的 [LibreOfficeKit.h](https://github.com/LibreOffice/core/blob/master/include/LibreOfficeKit/LibreOfficeKit.h)、[枚举](https://github.com/LibreOffice/core/blob/master/include/LibreOfficeKit/LibreOfficeKitEnums.h)、[按键](https://github.com/LibreOffice/core/blob/master/offapi/com/sun/star/awt/Key.idl)和[鼠标](https://github.com/LibreOffice/core/blob/master/offapi/com/sun/star/awt/MouseButton.idl)。对应读取的 blob 依次为 9c28a3ff348d65ee72af95760b9b12c1e8abefba、86b2fd23769fdb50f8fd0ddc4143063e7f0b303b、b07ff78dab5466aea22ba2859cb1c76dae65ba2c、678a75066eefe85dd26f43576d52ee36c6821db3。声明只读，未运行下载代码。