# 联合模型、桌面应用与 Android 文件任务

[联合实体版本](joint_physical.json)逐行读知识表并通过 HIA V9 校验后，给 [24 个城市](district_sheet.cjs)各发三个受控问句，询问国家、洲与货币。每个三元组必须齐全才写入表格。已知开发数据上有 23 条完整，Pretoria 没有通过。另有四个未知或不允许的问法拒答。这是程序化任务，输入城市名单固定，不能用它估计问答准确率。

## 已进行的试验

[桌面程序](district_pc.py)只把模型生成的 ASCII 字段写到独立空白工作目录，以单独的 LibreOffice 配置打开 CSV、另存为 ODS，关闭后从压缩包逐项比对，再次从 ODS 生成 PDF，检查文件头尾，退出后移除工作目录。当前本地软件验收为 23 行，92 个字段均匹配。该项只检查 PDF 容器，并不识别可视内容。

[Android 任务](district_android.py)要求只有一个已连接且可用的目标，输入必须与桌面读回的摘要一致。它在全新临时目录存放 CSV、按洲统计并排序，独立读取输出核对，最后仅删除本次生成的文件和目录。不得把 Android 容器当作真实手机。没有发送消息、接触联系人、读私人文件、安装应用、设置真实闹钟或预订。若外部执行服务不可用，记录失败，不能用本地排序代替设备验收。

## 新的跨模态复核

[声音协议](district_pilot.cjs)按该批输出生成 23 个合成草稿，每个草稿独有编号、日期和数量，场地名采用城市及货币代码。数字字段是算术生成的测试夹具。每次双向接收均要验证内容，拒绝复用，附同编号但换场地和音频擦除两个错误对照。内存中合成采样值，不播放。

[视觉流程](district_view.py)在原联合检查点冷读 11 个手写数字及字母原型。每页最多 12 行，生成两页独立的 Calc 文档，重新打开并转换 PDF。直接栅格化可见单元格，只按坐标切分六个格位。HIA 逐字形判决，另用空白表对照。主测为四倍缩放，另测二倍和六倍。主测要求 23 行全部匹配、空白全不匹配。错答、格式无效和显式拒绝分开。场地与服务字段不在六格投影中，通过本实验也不能据此签发完整预订回执。脚本不提交交易。

本方案在桌面 23 行试验之后、音频与视觉联合数据生成之前编写。已测试的知识题和旧协议不作为新留出。复现时用新的 OUT 目录。READ 为 [联合模型](joint_physical_zh.md)导出的知识字节，FIELD 为原手写关系，WEIGHTS 为三档导出根。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
node district_sheet.cjs "$READ" > "$OUT/cards.json"
python3 -IB district_pc.py < "$OUT/cards.json" > "$OUT/pc.json"
node district_pilot.cjs < "$OUT/cards.json" > "$OUT/audio.json"
python3 district_view.py "$WEIGHTS" "$FIELD" < "$OUT/audio.json" > "$OUT/view.json"
```

Android 脚本以标准输入接收 JSON 数组，依次为 cards 与 pc 两个对象。只在已授权的测试端执行。
