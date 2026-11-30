# 可逐样本读取的18条真实膜电压示例

`representative_waves.json.gz` 内含18条来自Allen Cell Types公开NWB的原始电压和注入电流ADC值、原始数据类型与转换因子，不做平滑、下采样、插值或额外量化。每条含提前12ms和随后20ms，中心区间80ms。源NWB网址和SHA256、供者、specimen、sweep、绝对采样索引、原采样率、真实上穿和官方时标一并提供。读取方法：

```python
import base64, gzip, json, numpy as np
with gzip.open('representative_waves.json.gz','rt') as f:
    row=json.load(f)['records'][0]
mv=np.frombuffer(base64.b64decode(row['raw_voltage']),dtype=row['voltage_dtype'])*row['voltage_factor_mV']
pa=np.frombuffer(base64.b64decode(row['raw_current']),dtype=row['current_dtype'])*row['current_factor_pA']
t_ms=(np.arange(len(mv))+row['first_recorded_index']-row['start_index'])*1000/row['rate_hz']
```

原训练集和已揭盲第8组分别取编号升序最先3只有重复放电的鼠，逐鼠按扫描序号和窗口起点取最早的0、1、≥2次放电窗。此样本有意包含脉冲前阈值、复位和静默案例，适合机制核查；供者分层的无偏评分须用完整队列。原索引及两段电压速度、当前注入见`count_row`。重构脚本`representative_waves.py`重新下载并验证原文件SHA、逐行断言生成的窗口与已归档时间戳和输入精确一致。