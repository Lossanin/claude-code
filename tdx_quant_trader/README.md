# tdxquant

一个基于通达信（TDX）接口的 Python 量化交易工具包。行情数据通过
[pytdx](https://github.com/rainx/pytdx) 对接通达信行情协议（参见官方接口文档
[https://help.tdx.com.cn/quant/](https://help.tdx.com.cn/quant/)），并在此基础上提供
策略回测/评测、模拟/实盘交易、本地数据存储与绩效分析。

目录结构沿用了通用 LLM Agent 项目的骨架（`agents/`、`tools/`、`evals/`、
`schemas/` 等），但**当前的交易决策是纯规则引擎，不涉及任何大模型调用**——
这是有意为之的设计决策，详见 [`docs/adr/0002-no-llm-in-decision-loop.md`](docs/adr/0002-no-llm-in-decision-loop.md)。
`llm/`、`prompts/` 目录目前是预留的占位符。

## 目录结构

```
tdx_quant_trader/
├── pyproject.toml            # 依赖与打包 (hatchling)
├── .env.example               # 环境变量模板
├── src/tdxquant/
│   ├── main.py                 # 统一CLI入口: fetch/backtest/paper/live
│   ├── config.py                # pydantic-settings 配置，从 .env 读取
│   ├── agents/
│   │   ├── planner.py            # Strategy 基类 + 策略注册表（"决策"）
│   │   ├── executor.py           # BacktestEngine（"执行" 历史回测）
│   │   └── strategies/           # 具体策略：双均线、RSI反转
│   ├── tools/                    # 有副作用的操作（行情拉取、下单执行）
│   │   ├── market_data.py         # pytdx 行情客户端封装
│   │   ├── broker_base.py         # 交易接口抽象
│   │   ├── paper_broker.py        # 准实盘：真实行情 + 模拟成交
│   │   └── tdx_live_broker.py     # 实盘下单（依赖 easytrader，见限制说明）
│   ├── prompts/                  # 预留，当前未使用（见 ADR-0002）
│   ├── schemas/                  # pydantic 结构化契约：Bar/Quote/Trade/EquityPoint
│   ├── memory/storage.py         # SQLite 持久化：K线/成交/资金曲线
│   ├── llm/                      # 预留，当前未使用（见 ADR-0002）
│   └── observability/            # 日志配置、绩效指标、报告图表
│
├── evals/                       # 回测即评测（见 ADR-0003）
│   ├── datasets/synthetic.py     # 确定性合成数据，跑评测不依赖网络
│   ├── scorers/strategy_scorer.py # 阈值打分，输出 pass/fail
│   └── run_eval.py                # 评测运行入口（可做CI门禁）
│
├── tests/
│   ├── unit/                     # 纯逻辑测试，不依赖网络
│   ├── integration/               # 需要真实TDX连接，默认跳过
│   └── fixtures/                  # 测试用固定数据说明
│
├── data/                          # 本地数据、SQLite库（gitignore）
├── logs/                          # 运行日志（gitignore）
├── scripts/fetch_history.py       # 一次性数据准备脚本
└── docs/adr/                      # 关键设计决策记录
```

## 安装

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e .            # 核心依赖
pip install -e ".[live]"    # 需要实盘下单时，额外装 easytrader
pip install -e ".[dev]"     # 跑测试需要 pytest
cp .env.example .env        # 按需修改配置，默认值已经够用
```

## 快速开始

```bash
# 1. 拉取历史日K线（600519 贵州茅台 / 000001.SZ 平安银行）
tdxquant fetch 600519 000001.SZ --freq D --total 2000

# 2. 用双均线策略跑一次快速回测（非正式，仅看指标）
tdxquant backtest 600519 --strategy ma_cross --fast 5 --slow 20 --lot 1000

# 3. 用真实行情跑准实盘模拟交易（不下真实订单）
tdxquant paper 600519 --strategy ma_cross --interval 5

# 4. 正式评测（阈值打分，pass/fail，可用于CI；不依赖网络的合成数据版本）
python evals/run_eval.py --strategy ma_cross --synthetic
```

数据默认存储在 `data/tdxquant.sqlite3`；运行日志在 `logs/tdxquant.log`；
回测结果的资金曲线图默认输出到 `data/equity_curve.png`。

## 策略编写

继承 `tdxquant.agents.planner.Strategy`，实现 `on_bar(self, dt, bars)`，
通过 `self.buy()/self.sell()/self.position()/self.cash()` 与撮合方交互。
同一份策略代码可以不改动地跑在三种执行后端上：

- `agents.executor.BacktestEngine`：历史数据回测/评测
- `tools.paper_broker.PaperBroker`：真实行情 + 模拟成交（准实盘）
- `tools.tdx_live_broker.TdxLiveBroker`：真实下单（实盘）

参见 `src/tdxquant/agents/strategies/ma_cross.py` 和 `rsi_reversion.py`，
新策略写好后在 `agents/planner.py` 的 `_STRATEGY_MODULES` 里注册即可被
CLI 和评测脚本识别。

## 关于实盘下单的重要说明

`pytdx`（以及 `help.tdx.com.cn/quant` 上的官方文档）定义的是**行情协议**，
并没有一套统一、跨券商可用的下单协议——每家提供通达信兼容交易端的券商都是
各自实现自己的下单接口，且大多只在 Windows 桌面客户端里通过 UI/DLL 暴露，
而不是 pytdx 用来拉行情的那个网络端口。

社区里事实上的解决方案是通过 UI 自动化驱动那个 Windows 客户端——本项目的
`TdxLiveBroker` 通过可选依赖 [easytrader](https://github.com/shidenggui/easytrader)
接入这条路径。要真正实盘下单，你需要：

1. Windows（或 Windows 虚拟机），并安装、登录好你的券商交易客户端；
2. `pip install -e ".[live]"`（安装 easytrader）；
3. 一个 easytrader 支持的客户端类型（如 `universal_client`、`ht_client` 等，
   具体请查阅 easytrader 文档）及其配置文件。

如果这些条件不满足，`TdxLiveBroker` 会直接抛出明确的错误，而不是假装连接成功。
日常开发和策略验证推荐用 `PaperBroker`（跨平台、无需券商客户端、用真实行情模拟成交）。

`tdxquant live` 要求显式传入 `--i-understand-this-uses-real-money` 才会运行，
作为最后一道确认。

## 风险声明

本项目仅为技术工具包/学习工具，不构成任何投资建议。示例策略（双均线、RSI反转）
仅用于演示框架用法，未经过参数优化和充分的样本外验证，**不建议直接用于实盘**。
使用 `TdxLiveBroker` 进行实盘交易前，请务必先用 `PaperBroker` 长期模拟验证，
从极小仓位开始，并自行承担全部交易风险。

## 测试

```bash
pytest                              # 单元测试（不依赖网络）
pytest tests/integration --run-network  # 需要真实公网出口到TDX服务器
```

`tests/unit` 已在本地验证全部通过（27 passed）。`tests/integration` 默认跳过，
因为本项目的沙箱环境无法直接验证 TDX 服务器连通性，请在有正常公网出口的
环境中加 `--run-network` 验证。

## 设计决策记录

- [`docs/adr/0001-src-layout-and-directory-mapping.md`](docs/adr/0001-src-layout-and-directory-mapping.md) — 目录结构与量化交易概念的映射关系
- [`docs/adr/0002-no-llm-in-decision-loop.md`](docs/adr/0002-no-llm-in-decision-loop.md) — 为什么当前不接入 LLM
- [`docs/adr/0003-backtest-as-eval.md`](docs/adr/0003-backtest-as-eval.md) — 回测即评测
