# 更新后模型的逐请求复核

[桥接程序](replay_fit.py)逐个加载[两种训练方式 S 与 E](RESULTS_ZH.md)的全部种子。按训练组的已渲染效用和已锁定最优规则重建采购比较，核对初始值与继续值，再由固定版本的 HIA 汇编器为每个部署生成采购、编码和解码入口。对每个入口穷尽 65,536 个字节参数对。12 份部署允许共享同一逻辑。实际调用[主线会话与结算](../content/shared/SESSION_ZH.md)和[像素内核](../formation/machine/NATIVE_ZH.md)。裁决者只能在付费后读到新信号。封存后复算四项质量，核对动作、位数、手续费、指数矩、J 和净 CE。

|语料|请求|视频采购|信号位|费用格|文件|HIA 混合字节|最大单次指数矩绝对差|
|---|---:|---:|---:|---:|---:|---:|---:|
|[CREMA-D](crema_delivery_v1.json)|2,784|2,004|0|12,024|11,136|30,781,440|1.67e−16|
|[RAVDESS](rav_delivery_v1.json)|5,760|5,760|3,504|34,560|23,040|88,473,600|2.23e−16|

每行含两个模型分支和三个种子。它们复用同一组人物和场景，不能据此增加统计样本数。全部 8,544 个请求均匹配，稠密乘加合计 1,200,304,896 次。HIA 实际执行 8,544 次采购、3,504 次编码、7,764 次解码和 119,255,040 次像素混合。CREMA-D 重编译后重复核对全部文件摘要，结果一致。没有将新控制器设为守护进程默认值。

沿用[训练环境](RESULTS_ZH.md)和[原 HIA 构建与会话路径](../formation/machine/NATIVE_ZH.md)，使用相同汇编器和已锁定的私有拟合证据。输出目录须为新目录。不同机次的计时会改变私有 JSON 摘要。若自行从头训练，应基于同一轮生成的统计、面板和权重建立新的核对记录。

```sh
export PYTHONPATH=".:../formation/machine:$PYTHONPATH"
for name in crema rav
do
  python3 replay_fit.py "$STUDY" "$PRIVATE" "$RUN" "$FORMATION_BUILD" "$BUILD" "$RUN/live" "$name" "$RUN/$name-delivery.json"
done
```
