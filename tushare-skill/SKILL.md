# DSA Skill - Tushare 数据分析扩展包

[Tushare Pro](https://tushare.pro) 数据的**智能分析层**，基于 Tushare 原始数据做 LLM 驱动的量化分析和选股决策。

> 本 Skill 是 [tushare-data](https://github.com/waditu/tushare-data)（Tushare 官方 Skill）的下游扩展，专注于数据分析和智能选股。

## 特性

- 🤖 **LLM 驱动分析** - DeepSeek/MiniMax 大模型综合研判
- 📊 **情绪评分** - 0-100 股票情绪量化评分
- 🔄 **批量处理** - 同时分析多只股票，支持全市场扫描
- ⏰ **定时推送** - 飞书机器人自动推送持仓报告
- 💾 **本地存储** - SQLite 数据库持久化分析结果

## 安装

### 前提条件

- 已安装 [tushare-data Skill](https://github.com/waditu/tushare-data)（Tushare 数据获取层）
- Python 3.10+
- SQLite 3

### 1. 克隆项目

```bash
git clone https://github.com/shuwey/dsa.git
cd dsa
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 填入你的配置
TUSHARE_TOKEN=your_tushare_token_here
LLM_API_KEY=your_llm_api_key
```

## 使用方法

### 方式一：命令行分析

```bash
# 分析单只股票
python main.py --code 002460

# 批量分析板块
python main.py --sector new_energy

# 运行定时推送
python main.py --cron
```

### 方式二：REST API

```bash
# 启动服务
python main.py
# 服务地址：http://localhost:8000

# 分析股票
curl -X POST http://localhost:8000/api/v1/analysis/analyze \
  -H "Content-Type: application/json" \
  -d '{"stock_codes": ["002460", "300750"], "selection_source": "manual"}'
```

### 方式三：在 OpenClaw 中使用

安装后，在 OpenClaw 对话中直接用自然语言：

```
帮我分析新能源板块，找出情绪最高的5只股票
```

## 交互示例

### 获取持仓股分析

```
帮我分析 002460 赣锋锂业最近的走势
```

输出：
```
📊 赣锋锂业 (002460) 分析报告

情绪评分: 82/100 (强烈看多)
操盘建议: 持有
趋势研判: 震荡偏强

技术面：
- K线形态：底部反弹，5日均线向上
- 成交量：较前日放量 15%
- MACD：金叉形成

板块信息：
- 涉及板块：锂、能源金属、新能源车
- 板块情绪：偏好

风险提示：
- 锂价波动较大，注意止损
```

### 批量筛选

```
帮我找出新能源板块中，换手率最高且情绪分数超过70的股票
```

## 工具说明

本 Skill 提供以下工具：

| 工具 | 说明 | 调用方式 |
|------|------|---------|
| `analyze_stock` | 分析单只股票 | `analyze_stock(code)` |
| `batch_analyze` | 批量分析 | `batch_analyze(codes)` |
| `get_sentiment` | 查询情绪分 | `get_sentiment(code)` |
| `sector_scan` | 板块扫描 | `sector_scan(sector_name)` |

### 底层数据来源

| 数据类型 | 来源 | 说明 |
|---------|------|------|
| 日线数据 | Tushare `daily` | 120积分可用 |
| 实时行情 | Tushare `realtime` | 120积分可用 |
| 资金流 | Tushare `moneyflow` | 需要2000积分 |
| 财务数据 | Tushare `financial` | 需要2000积分 |
| 龙虎榜 | Tushare `top_list` | 需要2000积分 |

> 💡 积分不足时，系统会自动降级使用可用数据源

## 项目结构

```
dsa/
├── tushare-skill/          # 本 Skill 目录
│   ├── SKILL.md            # 本文件
│   └── references/         # 接口文档
├── data_provider/           # 数据源层
│   ├── tushare_fetcher.py # Tushare 适配器
│   ├── akshare_fetcher.py # Akshare 适配器
│   └── base.py            # 统一抽象
├── src/
│   ├── analyzer.py         # 主分析器
│   └── core/pipeline.py    # 分析 Pipeline
├── main.py                 # 入口
└── requirements.txt
```

## 数据权限说明

| 积分 | 可用功能 |
|------|---------|
| 120 | 日线、实时行情、板块信息 |
| 500 | 资金流、板块数据 |
| 2000 | 财报、龙虎榜、指数 |

> 积分获取：https://tushare.pro/document/1?doc_id=13

## 与官方 tushare-data 的关系

```
tushare-data (官方)
     ↓ 获取原始数据
DSA Skill
     ↓ LLM 分析 + 智能决策
量化选股结果
```

- **tushare-data**：解决"怎么获取数据"的问题
- **DSA Skill**：解决"数据怎么分析"的问题

两者配合使用，让 AI 不仅能取数，还能帮你做投资决策。

## 示例输出

### 新能源板块分析 (2026-04-01)

| 代码 | 名称 | 收盘价 | 涨跌 | 情绪分 | 建议 |
|------|------|--------|------|--------|------|
| 603158 | 腾龙股份 | 12.28 | +10.04% | 78 | 观望 |
| 600875 | 东方电气 | 38.28 | +9.22% | 68 | 持有 |
| 300750 | 宁德时代 | 405.71 | +1.00% | 72 | 持有 |
| 002460 | 赣锋锂业 | 77.31 | -1.37% | 82 | 持有 |

---

*项目地址：https://github.com/shuwey/dsa*
*配套项目：[tushare-data](https://github.com/waditu/tushare-data)（Tushare 官方 Skill）*
