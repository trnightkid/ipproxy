# Proxy Pool — 开放代理池工具

自动爬取全球开放代理 IP，形成滚动更新的代理池，支持本地终端一键连接。

## 架构

```
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│   Crawler    │───▶│   Validator  │───▶│  Database    │
│  爬取代理源   │    │  异步验证    │    │  SQLite      │
└──────────────┘    └──────────────┘    └──────────────┘
                                                │
                        ┌───────────────────────┘
                        ▼
                 ┌──────────────┐    ┌──────────────┐
                 │   FastAPI    │───▶│  Web 仪表盘  │
                 │  REST API    │    │  Stripe 风格 │
                 └──────────────┘    └──────────────┘
                        │
                        ▼
                 ┌──────────────┐
                 │   CLI 工具   │
                 │  一键连接    │
                 └──────────────┘
```

## 快速开始

### 1. 启动服务器

```bash
# Windows
start.bat

# 或手动
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python server.py
```

服务器启动后：
- Web 仪表盘: http://127.0.0.1:8899
- 后台自动开始爬取和验证代理（每 5 分钟爬取，每 2 分钟验证）

### 2. 使用 CLI 工具

```bash
python cli.py on          # 连接最佳代理（自动设置系统代理+环境变量）
python cli.py on socks5   # 连接最佳 SOCKS5 代理
python cli.py off         # 断开代理
python cli.py status      # 查看代理池和连接状态
python cli.py list        # 列出可用代理
python cli.py list socks5 # 列出 SOCKS5 代理
python cli.py switch      # 切换到另一个代理
python cli.py best        # 查看最佳代理
```

### 3. Web 仪表盘

打开浏览器访问 http://127.0.0.1:8899

- 查看代理池统计（存活/总数/延迟）
- 协议分布和国家分布图表
- 代理列表（支持筛选和排序）
- 一键连接/断开代理
- 自动刷新（每 5 秒）

## 代理来源

| 来源 | 协议 | 格式 |
|------|------|------|
| proxyscrape.com | HTTP/SOCKS4/SOCKS5 | Text |
| geonode.com | 多协议 | JSON |
| proxy-list.download | HTTP/HTTPS/SOCKS4/SOCKS5 | Text |
| TheSpeedX/PROXY-List (GitHub) | HTTP/SOCKS4/SOCKS5 | Text |
| clarketm/proxy-list (GitHub) | HTTP | Text |

## 配置

编辑 `config.py` 自定义：

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `SERVER_PORT` | 8899 | 服务器端口 |
| `CRAWL_INTERVAL` | 300s | 爬取间隔 |
| `VALIDATE_INTERVAL` | 120s | 验证间隔 |
| `VALIDATE_TIMEOUT` | 8s | 单代理验证超时 |
| `VALIDATE_CONCURRENCY` | 150 | 并发验证数 |
| `MAX_FAIL_COUNT` | 3 | 最大失败次数后移除 |
| `MAX_PROXY_AGE` | 1800s | 失效代理保留时间 |
| `CRAWLER_PROXY` | 空 | 爬虫代理（绕过 GFW） |

### 绕过 GFW

如果代理源网站被墙，设置爬虫代理：

```bash
# 方式1: 环境变量
set CRAWLER_PROXY=http://127.0.0.1:7890
python server.py

# 方式2: 修改 config.py
CRAWLER_PROXY = "http://127.0.0.1:7890"
```

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/stats` | 代理池统计 |
| GET | `/api/proxies` | 代理列表（支持筛选） |
| GET | `/api/best` | 获取最佳代理 |
| GET | `/api/random` | 随机获取代理 |
| POST | `/api/refresh` | 立即刷新代理池 |
| POST | `/api/connect` | 连接代理 |
| POST | `/api/disconnect` | 断开代理 |
| GET | `/api/current` | 查看当前连接 |

## 技术栈

- **后端**: Python 3.12+, FastAPI, aiohttp (异步爬取+验证)
- **数据库**: SQLite (WAL 模式)
- **前端**: 原生 HTML/CSS/JS, Stripe 风格设计
- **CLI**: Python + winreg (Windows 系统代理设置)

## 文件结构

```
├── config.py          # 配置
├── database.py        # SQLite 数据层
├── crawler.py         # 异步代理爬虫
├── validator.py       # 异步代理验证器
├── pool_manager.py    # 池管理器（后台任务）
├── server.py          # FastAPI 服务器
├── cli.py             # CLI 工具
├── index.html         # Web 仪表盘
├── requirements.txt   # Python 依赖
└── start.bat          # Windows 启动脚本
```

## 注意事项

- 免费代理质量参差不齐，存活率通常在 10-30%
- 代理池需要几分钟预热（爬取+验证）
- SOCKS 代理无法设置为 Windows 系统代理，仅支持环境变量
- 使用完毕后请用 `python cli.py off` 断开代理

## VPS 部署

### 一键部署

```bash
python deploy.py
# 或指定参数
python deploy.py --host 149.104.30.168 --user agent --domain ipproxy.zvisioncom.com
```

部署脚本自动完成：
1. SSH 连接 VPS
2. 上传项目文件
3. 创建 Python venv + 安装依赖
4. 创建 systemd 服务 (`proxy-pool.service`)，开机自启 + 崩溃自动重启
5. 配置 Caddy 反向代理 + SSL 证书
6. 验证服务运行

### 部署后使用

```bash
# 本地 CLI 连接 VPS 上的代理池
python cli.py config https://ipproxy.zvisioncom.com

# 一键代理
python cli.py on
python cli.py on socks5
python cli.py off
python cli.py status
python cli.py list
```

### VPS 管理命令

```bash
ssh agent@149.104.30.168

# 服务管理
sudo systemctl status proxy-pool
sudo systemctl restart proxy-pool
sudo journalctl -u proxy-pool -f

# Caddy 管理
sudo systemctl reload caddy
sudo cat /etc/caddy/sites/ipproxy.zvisioncom.com.caddy
```

### 当前部署信息

| 项目 | 值 |
|------|-----|
| VPS | 149.104.30.168 (Ubuntu 24.04) |
| 域名 | https://ipproxy.zvisioncom.com |
| 服务端口 | 8899 |
| 项目路径 | /home/agent/proxy-pool/ |
| systemd 服务 | proxy-pool.service |
| Caddy 配置 | /etc/caddy/sites/ipproxy.zvisioncom.com.caddy |
