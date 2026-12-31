# 联合字段、配平和长度转移的桌面运行

输入为[此前的 R2/R3 审计材料](route_belief_ZH.md)。桌面 Node 22.24.0 与 Python 3.12.3 各自运行。第一次工作目录误指向父级，且 Python 的隔离导入模式遗漏同目录模块。采用上述材料的 tools/hcsn 目录并按原程序的 -B 命令导入后通过，求解与校验程序未改动。

[运行摘要](route_repro_cpu.json)保留 stdout 字节、摘要与 Python 核验输出。Node 的三个结果文件分别 2,451、19,514、42,587 字节，均与 V8 的固定报告逐字节一致。

* [原先验与原边际](route_joint_ZH.md)在两个 RMS 累计次序下，Python 以原 48 列核对两个完整成本区间。0.462 这个事后示例预算只允许 HCSN，通过事先预算 4 的则有两方。
* [统一边际与交换先验](route_match_ZH.md)核了 18 个字段。原本 346 个保护边际不同。零先验或各用原先验且各按原尺度计费，严格支持 HCSN。共享后验先验则支持 EWMA。当每一列都取两者中的较大尺度，六组都严格支持 EWMA。不能将其中任何一个计费方案宣称为唯一公平定义。
* [未用长度](route_transfer_ZH.md)核了 66,560 个观测串与 12 格的全部整数概率质量。原 48 列与原 EWMA 在格间分别胜 5 与 6，另 1 平。跨格平均约 71.2562% 对 71.2252%。编辑前二者分别 71.7339%、71.6198%，都更高。静态训练合同通过，跨长度强改进失败。

没有新标签、新主线提交或同等参数的 Transformer 对比。三组结果不作新的独立样本。下列命令从本研究目录运行，ROOT 是保存 task_edit_20261230_r2 子目录的本地目录。

```sh
sha256sum -c route_repro_cpu.sha256
for k in joint match transfer
do
  node "route_${k}.cjs" "$ROOT" | cmp - "route_${k}.json"
  python3 -B "route_${k}.py" --root "$ROOT"
done
```
