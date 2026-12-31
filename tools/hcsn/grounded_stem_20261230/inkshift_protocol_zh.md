# 手写配准与笔画距离的跨库盲测

在取得 USPS 新库原件前锁定[推理](inkshift.py)、[盲化](inkshift_custody.py)、[评分](inkshift_judge.py)和[独立复算](inkshift_check.cjs)。首要比较是 USPS 全部 2,007 项中 joint 相对 base 的正确数变化。单独列出纠正和退化的位置、四档计数和交互差，不能以四项中表现最好的替换 joint。全量不把拒绝算正确。阈值档作为补充，报告全分母正确、错认和拒绝，不以条件正确率晋级。这里只验证手写识别，不能用图像单项替代任务交付或证明持续自改。

## 输入及隔离

1. 旧 Semeion 1,593 张只作开发复测。此前已知若干类别错误集中，不能再宣称新留出。镜像与顺序见[旧协议](semcard_protocol_zh.md)。base 在全量与拒绝两档必须分别重现旧 full 和 joint 的全部视觉预测。这里的 joint 表示新几何组合，旧 joint 仅表示两路门控。V8 复算得到 101,952 字节，SHA256 为 `c361c40277b3d2dcf8a8dd47d779d05f778d9e71244021cac77e311257058e32`。
2. USPS 使用 [The Elements of Statistical Learning 的 zip.test 分发镜像](https://github.com/omelnikov/data/blob/e0f1daaead58b2c71f3f99cbe4ccd4c0ea7fb6e9/zip-code/zip.test) 与[同字节镜像](https://github.com/IanFla/Statistical-Learning/blob/916f35ed8d55d1a60d9ef1b0577814930c6d7e01/data/zip.test)。是纯文本，Git blob `23735506553880da7c509fbf31e833fcdb11f082`，2,029,542 字节。GitHub fetch_file 指定固定 ref、path、encoding=base64，去掉传输换行再解码。来源、已去倾斜处理、标签列与类频数按 [ElemStatLearn 说明](https://github.com/cran/ElemStatLearn/blob/253e54016d004ac67879b594311651be3debbed4/man/zip.train.Rd)。不使用其 7,291 个训练样本。组织默认分支未检索到该数字测试文件，也未在已查分支清单中发现同名研究。仍可能存在未索引的历史使用。只描述相对本次冻结读出器和数据源的转移。
3. USPS 去掉每行首字段，将其余 256 个强度从 [−1,1] 映射到 [0,1]，对 2×2 不重叠区域求和乘 4，再用精确十进制取最近偶舍入，范围为 0 至 16。按 SHA256("inkshift.v1/image/"+十进制不补零的零基行号) 升序。盲输入只有逐张行优先 64 字节墨量，不含排序键、测试行号、文件来源、类别或模板编号。模型不使用跨图统计、邻接顺序或类别配额。原件和评分区与推理区分离。
4. 读取原件后禁止据观测结果修改版式、参数或样本。先封存每库的预测摘要，旧库和新库分别评分。若有格式错误或实现失败，保留首轮证据，修复只作明确注明的复测。不发布原件或原声。两个数据集各自报分，不混作同分布。

## 四档权重

|档位|二阶矩配准|笔画距离|
|---|---|---|
|base|无|无|
|align|有|无|
|morph|无|有|
|joint|有|有|

所有档位共享原人工笔画、网格和三种光学距离。配准对输入和图库作完全相同的处理。按墨量中心去平移，斜率取横纵协方差除以纵方差与 0.25 的较大值后减半，截到 ±0.25。按消去斜率后的横向标准差和原纵向标准差缩放，目标为 1.6 与 2.15 格，倍率分别限 [0.72,1.12] 和 [0.90,1.12]。逆变换至中心 (3.5,3.5)，双线性采样、图外零填。保留原有光学特征中的有限居中。这里利用人工模板的大致尺寸，限幅用于保留细长和倾斜结构。

形态距离把至少半墨量的点视作前景，在八邻域做三次取最小值传播，水平和竖直代价 5/15，对角 7/15，上限 1。三步外的路径代价必达上限。给定坐标差的绝对值 a、b，未截断的最短代价是 (5 max(a,b)+2 min(a,b))/15。V8 独立核对全部 4,096 对位置，整数距离表 JSON 的 SHA256 为 `fad9eb1aa31881349f2a0ceb405370b5bad09f01647bad7098ee874cdb5cb91e`。每个前景点权重相同，弱墨无半墨点时使用墨量分布。两幅图各用己方前景加权对方距离，取两方向的均值再乘 4,096 并取最近偶舍入。按权重 8 加入原 6、4、3 三个光学代价。所有代价先在同一模板相加再按类取最小，避免让不相容笔形拼成一个数字。上下限合成代价为 0 至 139,264。

用真实 HIA rank 对十个整数代价逐图排序，原下标较小者在同分时优先。四档合计旧库 6,372 次、新库 8,028 次。拒绝档仅用事先定义的整数规则复算，要求最低分 m 小于次低 n、m 不超过 106,496，且 1000(n−m)≥120n。空图直接拒绝。两次光学变换与代价在 CPU 上完成，HIA 只负责排序。本批没有给物理 F32 主干安装新参数。

## 独立重放

先检查 inkshift.sha256。推理目录只放 inkshift.py、audcard_gate.py、audcard_predict.py、optical_bank.py、optical_weights.json、pen_motion_weights.json、pen_motion_v2_weights.json、meta_source.py、hia_draft.py。另备原 VM_ROOT。保管区放 inkshift_custody.py、inkshift_judge.py，旧库复测另需 semcard_rated.json。使用原 Python 3.12、NumPy 单线程环境。MODE 分别为 --sem 与 --usps，RAW 指向该库单个原始文件。以下每库使用各自独立目录。V8 的 --sem 校验固定 CRLF 版本。按需用 base、align、morph、joint 任一档替换 all 重放，评分固定只接受完整四档的 all 执行。

```sh
node inkshift_check.cjs --selftest
node inkshift_check.cjs "$MODE" < "$RAW"
"$NUM_PY" -IB "$PRED/inkshift.py" --selftest
python3 -IB "$CUSTODY/inkshift_custody.py" "$MODE" < "$RAW" > dots
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 "$NUM_PY" -IB "$PRED/inkshift.py" "$VM_ROOT" all < dots > prediction
P=$(sha256sum prediction | cut -d' ' -f1)
```

在预测摘要持久封存后才运行对应的评分进程。

```sh
cat prediction "$RAW" | python3 -IB "$CUSTODY/inkshift_judge.py" "$MODE" "$P" > report
```
