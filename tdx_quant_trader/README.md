# tdx_quant_trader

一个基于通达信（TDX）接口的 Python 量化交易程序骨架。行情数据通过
[pytdx](https://github.com/rainx/pytdx) 对接通达信行情协议（参见官方接口文档
[https://help.tdx.com.cn/quant/](https://help.tdx.com.cn/quant/)），并在此基础上提供
策略回测、模拟/实盘交易、本地数据存储与绩效分析。

## 功能模块

| 模块 | 路径 | 说明 |
|---|---|---|
| 行情数据获取 | `tdxquant/data/market_data.py` | 基于 `pytdx.hq.TdxHq_API`，支持多服务器自动切换、K线历史分页拉取（突破单次800根限制）、批量实时行情快照 |
| 数据存储与分析 | `tdxquant/data/storage.py`, `tdxquant/analysis/report.py` | SQLite 本地化存储K线/成交/资金曲线；绩效指标计算与资金曲线/回撤图表输出 |
| 策略回测框架 | `tdxquant/backtest/engine.py`, `metrics.py` | 事件驱动回测引擎，内置A股手续费+印花税模拟；策略基类可在回测/模拟/实盘间零改动复用 |
| 自动下单交易 | `tdxquant/trading/` | `PaperBroker`（准实盘：真实行情+模拟成交，跨平台开箱即用）与 `TdxLiveBroker`（实盘：对接 easytrader 驱动券商通达信客户端下单，见下方限制说明） |

## 目录结构

```
tdx_quant_trader/
├── tdxquant/
│   ├── config.py              # 服务器列表、手续费率等全局配置
│   ├── utils/symbols.py       # 股票代码 <-> (market, code) 转换
│   ├── data/
│   │   ├── market_data.py     # pytdx 行情客户端封装
│   │   └── storage.py         # SQLite 存储层
│   ├── strategy/
│   │   ├── base.py            # 策略基类（券商无关接口）
│   │   └── examples/          # 双均线交叉、RSI反转 示例策略
│   ├── backtest/
│   │   ├── engine.py          # 回测引擎（同时充当"broker"）
│   │   └── metrics.py         # 收益率/回撤/夏普/胜率等指标
│   ├── trading/
│   │   ├── broker_base.py     # 交易接口抽象
│   │   ├── paper_broker.py    # 准实盘：真实行情 + 模拟成交
│   │   └── tdx_live_broker.py # 实盘下单（依赖 easytrader，见限制说明）
│   └── analysis/report.py     # 绩效报告与图表
├── scripts/
│   ├── fetch_history.py       # 拉取并保存历史K线
│   ├── run_backtest.py        # 运行回测
│   ├── run_paper_trade.py     # 运行准实盘模拟交易
│   └── run_live_trade.py      # 运行实盘交易（需 easytrader）
└── tests/                     # 不依赖网络的单元测试（pytest）
```

## 安装

```bash
cd tdx_quant_trader
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## 快速开始

```bash
# 1. 拉取历史日K线（600519 贵州茅台 / 000001.SZ 平安银行）
python scripts/fetch_history.py 600519 000001.SZ --freq D --total 2000

# 2. 用双均线策略回测
python scripts/run_backtest.py 600519 --strategy ma_cross --fast 5 --slow 20 --lot 1000

# 3. 用真实行情跑准实盘模拟交易（不下真实订单）
python scripts/run_paper_trade.py 600519 --strategy ma_cross --interval 5
```

数据默认存储在 `var/tdxquant.sqlite3`；回测结果的资金曲线图默认输出到
`var/equity_curve.png`。

## 策略编写

继承 `tdxquant.strategy.base.Strategy`，实现 `on_bar(self, dt, bars)`，
通过 `self.buy()/self.sell()/self.position()/self.cash()` 与撮合方交互。
同一份策略代码可以不改动地跑在三种"broker"上：

- `BacktestEngine`：历史数据回测
- `PaperBroker`：真实行情 + 模拟成交（准实盘）
- `TdxLiveBroker`：真实下单（实盘）

参见 `tdxquant/strategy/examples/ma_cross.py` 和 `rsi_reversion.py`。

## 关于实盘下单的重要说明

`pytdx`（以及 `help.tdx.com.cn/quant` 上的官方文档）定义的是**行情协议**，
并没有一套统一、跨券商可用的下单协议——每家提供通达信兼容交易端的券商都是
各自实现自己的下单接口，且大多只在 Windows 桌面客户端里通过 UI/DLL 暴露，
而不是 pytdx 用来拉行情的那个网络端口。

社区里事实上的解决方案是通过 UI 自动化驱动那个 Windows 客户端——本项目的
`TdxLiveBroker` 通过可选依赖 [easytrader](https://github.com/shidenggui/easytrader)
接入这条路径。要真正实盘下单，你需要：

1. Windows（或 Windows 虚拟机），并安装、登录好你的券商交易客户端；
2. `pip install easytrader`；
3. 一个 easytrader 支持的客户端类型（如 `universal_client`、`ht_client` 等，
   具体请查阅 easytrader 文档）及其配置文件。

如果这些条件不满足，`TdxLiveBroker` 会直接抛出明确的错误，而不是假装连接成功——
一个"看似能用实则不通"的实盘接口比明确报错更危险。日常开发和策略验证推荐用
`PaperBroker`（跨平台、无需券商客户端、用真实行情模拟成交）。

`run_live_trade.py` 要求显式传入 `--i-understand-this-uses-real-money`
才会运行，作为最后一道确认。

## 风险声明

本项目仅为技术骨架/学习工具，不构成任何投资建议。示例策略（双均线、RSI反转）
仅用于演示框架用法，未经过参数优化和充分的样本外验证，**不建议直接用于实盘**。
使用 `TdxLiveBroker` 进行实盘交易前，请务必先用 `PaperBroker` 长期模拟验证，
从极小仓位开始，并自行承担全部交易风险。

## 测试

```bash
pytest tests/ -v
```

测试全部为纯逻辑测试（回测引擎、指标计算、存储层、代码解析），不依赖网络，
已在本地验证全部通过。行情模块 (`market_data.py`) 依赖真实网络连接到通达信
行情服务器，在网络受限的沙箱环境中无法直接验证连通性，请在有正常公网出口的
环境中运行 `fetch_history.py` 验证。
