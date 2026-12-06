# 单品生鲜定价与补货：可复现练习

> 这是合成数据上的单品练习，不是实际赛题提交稿，也不提供任何真实经营建议。

## 摘要

针对次日定价与补货，本文在按日期拆分的训练期拟合对数需求模型，用最后一段数据与历史均值对照。测试期 MAE 为 {{result:validation.mae:2}}，均值基线为 {{result:validation.baseline_mae:2}}。在历史均值成本情景和训练价格范围内，推荐售价为 {{result:pricing.price:2}}，补货量为 {{result:pricing.stock:2}}，预计单日贡献为 {{result:pricing.contribution:2}}。在预设成本和损耗压力情景下，最优价格介于 {{result:pricing.stress_min:2}} 至 {{result:pricing.stress_max:2}}，因此不把基准情景的单一点价当作通用结论。

## 数据与验证口径

按日期保留 {{result:data.train_days:0}}训练、{{result:data.calibration_days:0}}校准和 {{result:data.test_days:0}}测试。测试日价格视为下单时已知，不使用该日或后续销量来拟合模型或选择误差带。历史均值只用训练期销量；两个模型在相同测试日上计算平均绝对误差。

| 测试指标 | 结果 |
|---|---:|
| 对数需求模型 MAE | {{result:validation.mae:2}} |
| 训练历史均值基线 MAE | {{result:validation.baseline_mae:2}} |
| 校准期绝对误差带半径 | {{result:validation.radius:2}} |
| 该误差带在测试期的实际覆盖率 | {{result:validation.coverage_pct:1}} |

误差带用校准期绝对误差的 {{result:validation.calibration_quantile:0}} 经验分位数确定，但测试覆盖率比该分位数低 {{result:validation.coverage_shortfall:0}}。点预测误差较小不代表区间可靠；本例不把这个误差带作为达到目标覆盖率的区间，更不把它外推到真实商超数据。

## 模型与定价

对训练期售价、销量取对数拟合线性关系，反变换时用训练残差乘子均值校正；拟合价格弹性为 {{result:pricing.elasticity:3}}。补货量由预计销量除以“可售比例”得到。扣除批发货物成本的单日贡献为预计销量乘以“售价减去损耗调整后的单位成本”。这不是扣除人工、租金等固定开支的净利润。

仅在训练观察到的价格范围内求最优；将可行驻点与两个边界比较，并用网格扫描独立核对目标值。下图展示同一口径下，价格决策与预计贡献之间的关系。

![训练价域中的单日贡献曲线，圆点为约束最优价](figures/fig_price_contribution.svg)

**图 1｜单日贡献与售价。** 在 {{result:pricing.min_price:2}} 至 {{result:pricing.max_price:2}} 内，标记处对应售价 {{result:pricing.price:2}}、预计销量 {{result:pricing.sales:2}} 与预计贡献 {{result:pricing.contribution:2}}。候选点寻优与网格最优的目标值之差为 {{result:validation.grid_gap:4}}；该对照只核验当前目标函数的求解，不验证需求模型对现实是否有效。

## 灵敏度与局限

以训练期历史成本均值、损耗率 {{result:pricing.loss_pct:2}} 为基准，按预先设定的批发价、损耗率单项和联合扰动逐一重求最优；完整结果见 `out/sensitivity.csv`。压力情景下的最优价区间为 {{result:pricing.stress_min:2}} 至 {{result:pricing.stress_max:2}}。区间展示对成本假设的依赖，不是价格估计的置信区间。

真实数据中，缺货会截断可观测销量，促销也可能同时影响价格与需求。预测检验不能证明价格的因果效应；有此类影响时，不把本例的弹性或最优价直接用于外推，应另行设计识别与验证方案。
