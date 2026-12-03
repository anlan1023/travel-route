# data 目录说明

本目录存放景点数据的采集与清洗脚本，以及清洗后的中间数据。

## 文件说明

| 文件 | 用途 |
| --- | --- |
| `spider.py` | 按城市分页抓取景点列表，输出 `data.csv`。需自行配置 Cookie 环境变量 |
| `data_clean.py` | 对 `data.csv` 做清洗，输出 `clean.csv` |
| `csv_to_sql.py` | 将 `clean.csv` 转换为可执行的 SQL 插入语句 |
| `data.csv` / `clean.csv` | 采集与清洗结果，**不纳入版本管理** |

## 为什么 CSV 不进仓库

CSV 中的景点名称、图片链接、价格等信息来源于第三方旅游平台，版权归原平台所有，不适合随开源代码分发。仓库只保留脚本，方便你用自己的账号重新采集。

## 使用提醒

- 运行 `spider.py` 前需配置 `CTRIP_COOKIE`、`CTRIP_RMSTOKEN`、`CTRIP_CLIENT_ID`
- 脚本默认在请求间随机休眠 1–5 秒，请勿调小，避免给对方服务器造成压力
- 仅用于学习研究，请遵守目标站点的服务条款与 robots 协议
