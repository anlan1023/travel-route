# Travel Route · 智能旅游路线规划平台

一个基于 Django 的旅游景点与攻略分享平台，并集成了基于 LangGraph + DeepSeek 的 AI 路线规划助手。

用户可以在平台上浏览景点、收藏与评论、发布旅游攻略；输入城市、天数、预算和偏好后，AI 助手会流式输出一份可直接执行的行程方案。

## 界面预览

**首页**：城市主题头图、猜你喜欢推荐位

![首页](docs/screenshots/style-refresh/home-desktop.png)

**旅游攻略社区**：支持关键词与城市组合筛选

![旅游攻略社区](docs/screenshots/style-refresh/guides-desktop.png)

**AI 路线规划**：左侧填写条件，右侧实时展示 LangGraph 执行过程

![AI 路线规划](docs/screenshots/style-refresh/planner-desktop.png)

**规划结果**：分日路线表、高德地图连线与逐站景点卡片

![规划结果](docs/screenshots/style-refresh/plan-success-results-desktop.png)

## 功能特性

**景点浏览**
- 按城市、关键词、评分筛选景点，查看详情、票价与地理位置
- 景点收藏与评论，支持在个人中心统一管理

**旅游攻略**
- 攻略列表与详情页，支持图文混排
- 在线创建攻略，可关联平台内的景点
- 个人攻略管理

**AI 路线规划**
- 输入城市、天数、预算、出行人群与偏好，生成分日行程
- 通过 SSE 流式返回，边生成边展示，无需等待整段完成
- 生成的路线可落库保存并查看历史记录

**账号系统**
- 注册、登录、个人资料与头像上传
- 基于 Django 权限体系的后台管理（django-simpleui 定制界面）

## 技术栈

| 层次 | 技术 |
| --- | --- |
| Web 框架 | Django 6.1 |
| 数据库 | MySQL 8.0 |
| AI 编排 | LangGraph 0.4、LangChain 0.3 |
| 大模型 | DeepSeek（OpenAI 兼容接口） |
| 后台界面 | django-simpleui |
| 地图 | 高德地图开放平台 |
| 数据处理 | pandas、requests |

## 目录结构

```
travel_route/
├── accounts/           # 用户账号：注册登录、个人中心、收藏管理
├── travel/             # 景点：列表、详情、收藏、评论
├── guides/             # 攻略：列表、详情、创建、关联景点
├── planner/            # AI 路线规划
│   ├── Agent/          # LangGraph 编排层
│   │   ├── Tools/      # 智能体可调用工具（景点检索等）
│   │   └── Utils/      # 提示词、LLM 封装、路线处理
│   ├── services.py     # 规划业务逻辑
│   └── views.py        # 页面与流式接口
├── travel_route/       # 项目配置：settings、路由、WSGI/ASGI
├── templates/          # 全站页面模板
├── static/             # CSS、JS、图片
├── data/               # 数据采集与清洗脚本
├── media/              # 用户上传文件（不纳入版本管理）
├── requirements.txt
└── manage.py
```

## 快速开始

### 环境要求

- Python 3.12+
- MySQL 8.4+（Django 6.1 的硬性要求，8.0 会直接报 NotSupportedError）
- Windows 下安装 `mysqlclient` 可能需要先准备编译环境，若安装失败可改用预编译 wheel，或临时替换为 `pymysql`

### 1. 克隆并创建虚拟环境

```bash
git clone https://github.com/<your-name>/travel_route.git
cd travel_route

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. 准备数据库

先创建数据库：

```sql
CREATE DATABASE travel_route_base DEFAULT CHARACTER SET utf8mb4;
```

### 3. 配置环境变量

复制模板并填写：

```bash
cp .env.example .env
```

| 变量 | 说明 | 是否必填 |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Django 密钥，生产环境必须更换 | 是 |
| `DJANGO_DEBUG` | 调试开关，生产环境设为 `False` | 否，默认 `True` |
| `DJANGO_ALLOWED_HOSTS` | 允许访问的域名，逗号分隔 | 是 |
| `MYSQL_DATABASE` / `MYSQL_USER` / `MYSQL_PASSWORD` / `MYSQL_HOST` / `MYSQL_PORT` | 数据库连接 | 是 |
| `DEEPSEEK_API_KEY` | DeepSeek API Key，AI 规划功能必需 | 使用 AI 功能时必填 |
| `DEEPSEEK_BASE_URL` / `DEEPSEEK_MODEL` | 接口地址与模型名 | 否，已有默认值 |
| `GAODE_MAP_AK` | 高德「Web 服务」类型 Key | 使用地图时必填 |
| `CTRIP_COOKIE` / `CTRIP_RMSTOKEN` / `CTRIP_CLIENT_ID` | 数据采集脚本用，普通使用无需配置 | 否 |

项目内置了轻量的 `.env` 解析，无需额外安装 `python-dotenv`。

### 4. 初始化数据表

```bash
python manage.py migrate
```

如需导入示例景点与攻略数据：

```bash
mysql -u root -p travel_route_base < 旅游攻略初始化数据.sql
```

### 5. 启动

```bash
python manage.py runserver
```

- 前台首页：http://127.0.0.1:8000/
- 后台管理：http://127.0.0.1:8000/admin/

首次使用后台需要创建管理员账号：

```bash
python manage.py createsuperuser
```

## 测试

```bash
python manage.py test
```

当前共 78 个用例，覆盖四块核心逻辑：

- **路线规划**：预算与天数解析、候选景点排序、站点生成、路线质量校验
- **旅游攻略**：表单清洗、图片校验、关联景点名称解析、攻略创建与检索
- **景点模块**：列表筛选、收藏切换、评论校验、详情页状态
- **账号模块**：资料表单校验、头像上传限制、收藏查询隔离

## 关于示例数据

仓库不包含从第三方平台抓取的原始 CSV 数据（`data/*.csv`），因为其版权归原平台所有。仅保留采集与清洗脚本，供学习参考。

若需要重新采集，请先配置自己的 Cookie 后运行 `data/spider.py`，并自行控制请求频率、遵守目标站点的服务条款与 robots 协议。

## 安全提示

- `.env`、`media/`、数据库文件均已加入 `.gitignore`，请勿强制提交
- 部署到公网前务必设置 `DJANGO_DEBUG=False`，并更换 `DJANGO_SECRET_KEY`
- 高德 Key 建议配置 IP 白名单，避免泄露后被他人消耗配额
- 发现安全问题请通过 `SECURITY.md` 中的渠道反馈，不要直接提公开 issue

## 贡献

欢迎提交 issue 与 pull request，具体规范见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 许可证

本项目基于 [MIT License](LICENSE) 开源。

## 免责声明

本项目仅用于学习与技术交流。平台内的景点信息、图片及攻略内容版权归原作者或原平台所有，使用者应自行确保其使用行为符合相关法律法规与第三方平台的服务条款。
