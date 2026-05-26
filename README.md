# CS 饰品 7 日低价追踪

从 **Buff**、**悠悠有品** 获取指定 CS2 饰品最近 7 天的在售底价走势，并计算低价浮动指标。

## 功能

- 使用**中文饰品名**查询（如 `AK-47 | 红线 (久经沙场)`）
- Buff：通过 Cookie 调用非官方 API，拉取约 7 日历史底价
- 悠悠有品：搜索模板、获取当前底价；尝试走势 API，失败时合并 **SQLite 本地采集** 数据
- 输出：控制台报告、可选 `output/report.json` 与 `report.csv`

### 低价浮动指标

| 指标 | 说明 |
|------|------|
| `min_7d` / `max_7d` | 7 日内每日底价的最小/最大 |
| `spread` | 最高价 − 最低价 |
| `spread_pct` | 浮动幅度百分比 |
| `change_7d` | 最近一日相对最早一日价差 |

## 安装

```bash
cd e:\cs_demo
pip install -r requirements.txt
copy .env.example .env
```

编辑 `.env`，填入 Buff Cookie：

1. 浏览器登录 [buff.163.com](https://buff.163.com)
2. F12 → Network → 任意 `buff.163.com/api` 请求 → 复制 Request Headers 中的 `Cookie`
3. 写入 `.env`：`BUFF_COOKIE=...`

悠悠有品（可选，搜索与现价接口可能需要登录）：

1. 登录 [youpin898.com](https://www.youpin898.com)
2. F12 → Network → 筛选 `api.youpin898.com` → 复制请求头 `Authorization` 中的 Token
3. 写入 `.env`：`YOUPIN_TOKEN=...`（可带或不带 `Bearer ` 前缀）

## 使用

```bash
# 复制示例列表并编辑
copy items.example.txt items.txt

# 查询（默认 buff + youpin）
python -m src.main query --items items.txt

# 单件查询 + ASCII 图
python -m src.main query -n "AK-47 | 红线 (久经沙场)" --chart

# 仅 Buff
python -m src.main query -i items.txt -p buff

# 导出 JSON/CSV
python -m src.main query -i items.txt -o output

# 每日采集现价到本地库（悠悠有品 7 日历史兜底）
python -m src.main collect -i items.txt
```

建议用 Windows **任务计划程序** 每天执行一次 `collect`，满 7 天后悠悠有品可显示完整浮动。

## 配置

[`config.yaml`](config.yaml)：

- `days`: 历史天数（默认 7）
- `request_delay_sec`: 请求间隔，降低风控概率
- `sqlite_path`: 本地采集数据库路径

## 已知限制

| 情况 | 说明 |
|------|------|
| Buff Cookie 过期 | 会提示重新配置 `.env` |
| 悠悠有品需登录 | 配置 `YOUPIN_TOKEN` |
| 悠悠有品 7 日 API | 无稳定公开接口；先尝试多个推测端点，失败则依赖 `collect` |
| 中文名不唯一 | 未精确匹配时选用在售最多的一项，并在 stderr 列出候选 |
| 非官方接口 | 平台改版后需更新 `src/platforms/` 下对应客户端 |

## 项目结构

```
src/
  main.py              # CLI: query | collect
  platforms/buff.py    # Buff 搜索与历史价
  platforms/youpin.py  # 悠悠有品搜索、现价、采集
  analysis/fluctuation.py
  storage/sqlite.py
  report/
tests/
  test_fluctuation.py
```

## 测试

```bash
python -m unittest tests.test_fluctuation -v
```
