# 桌面和 Android 端的结果复核

在[原失败记录](district_results_zh.md)之后，调度服务恢复，使用相同请求标识重试，首次两端实际执行均成功。桌面按原程序在临时配置中将 CSV 存为 ODS、解包读回、再打开并导出 PDF。92 个字段全等，PDF 仅检查文件头尾。Android 首次使用本地 Calc 回执。再从外部桌面进程取回输出，用这份回执重新组织输入，另起一次 Android 文件任务。两次 Android 运行返回完全相同的排序摘要和区域统计。桌面与本地回执也一致。这是同一批 23 条记录的重放。

三个进程均正常退出，完整读回输出。三次各自删除了临时目录。只有合成任务输入。未发送消息、安装应用、查看用户资料或变更系统设置。保留[结果和标准输出摘要](district_hosts.json)，省略主机名、设备标识和会话元数据。该摘要能验证输出一致，不能独立证明设备来源。SDK 37 和 x86_64 也不足以确认是真机。Android 端未启动应用，设备命令由固定适配器产生。未验证物理手机视觉操作、开放指令规划、真实用户独立消费或日常任务级成功率。

```sh
node district_sheet.cjs "$READ" | node district_hosts.cjs
node joint_adapter_test.cjs "$TYPED_READ"
node joint_adapter.cjs "$TYPED_READ" "$OUT/legacy.read"
node district_sheet.cjs "$OUT/legacy.read" | node district_hosts.cjs
```

另以新版州府联合权重实际读回文件核对旧接口。原始表直接读报 physical read mismatch。投影后 7,119 个路径比对无误，378 条错误类型全拒绝，Georgia 分别映射 Tbilisi 和 Atlanta。旧二跳从不加区分时的 315 条恢复到 187 条。重跑独立地理检查器得到 rescore=true、pass=false。接口兼容得到恢复，原任务质量的失败仍保留。最后一条指令仅验证同一输入可复用回执，不增加设备实测次数。
