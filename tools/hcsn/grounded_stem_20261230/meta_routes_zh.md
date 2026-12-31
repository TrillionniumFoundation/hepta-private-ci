# 第六代母体的地址流、知识增量与两端回读

在 [双模式母体](meta_hybrid_zh.md) 上用 [范围限制](meta_scope.py) 安装原有 315 条类型化关系，再写入 3 条新关系。已知标签的补录、传输和执行实验，不计入盲测分数。全部模型运算使用 CPU，无梯度。

[南非政府资料](https://www.gov.za/about-sa/south-africas-provinces)分别列出 Pretoria、Cape Town、Bloemfontein 三个首都及其职能。只写三座城市到国家的反向归属边，保留国家到单一首都的拒答。职能没有写入。词典新增三个英文名，解析器逐一检查国家、区域和币种三套模板。新增归属地址为 540，区域和币种由第二跳取得。其他旧实体的一跳读出保持。

## 因果链与边界

1. 符号入口把词转成地址 i。低五位 a、高五位 b、校验字 (3a+5b+7) mod 32 和冲刷字 31 形成四帧。连续状态输出经 MEM 和 PRED 的六个坐标取整到偏移 4 的 Q20。HIA V9 要求三次就绪、各位幅度至少 10486 个单位、有效范围及校验。三项系数 3、5、−1 在模 32 下均可逆，故任一有效字内非零替换必拒，两个错误可抵消。末帧只冲刷，不属于三字校验。此机制没有来源认证。
2. 同一套权重在独立冷态读出关系。HIA 核验行标签、还原七类边。JS 的独立表遍历和 Python 的实际权重读出分别计算结果并比对。文本模板、词典、逆码和执行器均在模型外，未测任意自然语言或连续模式直接更新冷态的能力。
3. [模型收据](meta_routes.json)中，独立控制为 1,017 次通过、79 次拒绝。实际连续查询覆盖 1,017 个地址和 26 个城市，1,043 个正常包通过，1,043 个未就绪前缀拒绝。冷态查表 1,118 次及 1 次拒绝。三条边改变 15 个整数、595 个 F32 位型。知识区外对照漂移为零，保留 129 条动作检查、512 个概率数和 70 步草拟轨迹。两次逆向编辑先恢复类型化基线，再恢复母体完整摘要。
4. 旧表 23 行内容摘要不变，新表 26 行覆盖 24 个国家。校验依据是明确写入的事实与传递一致性，未独立审查全部地理标签。两次本地生成的交接数据逐字节相同。[跨端收据](meta_routes_hosts.json)来自受控桌面和一个 SDK 37 x86_64 的 Android 目标。桌面 Calc 在独立配置中创建 ODS 并重读 104 个字段，PDF 只查文件头尾。Android 文件工具按区域和城市排序并统计，核对 5、5、10、1、2、3。两端临时目录均清除，Android 应用启动数为零。没有实体验机、第三方消费或独立签发的证明。

## 复现

按母体文档生成 final6.bin 与原有 typed.read，使用新输出文件。最后的 Android 步骤仅在指定、已授权、单目标测试桥上执行。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
node meta_routes.cjs | python3 -IB meta_routes.py "$WEIGHTS" "$OUT/final6.bin" "$TYPED_READ" "$OUT/cards.json"
python3 -IB meta_routes_pc.py < "$OUT/cards.json" > "$OUT/pc.json"
python3 -IB -c 'import sys,json;print(json.dumps([json.load(open(f)) for f in sys.argv[1:]]))' "$OUT/cards.json" "$OUT/pc.json" | python3 -IB district_android.py
node meta_routes_check.cjs "$OUT/cards.json"
```

最后一个命令也可省略参数，离线核对已发布收据及独立遍历结果。控制台块摘要只核验内容一致性。
