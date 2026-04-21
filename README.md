# 百度快递查询 MCP Server

一个面向个人本地使用的 Python STDIO MCP Server。

它会使用 Playwright 打开百度搜索结果页，搜索快递单号，并从页面中提取可见的物流摘要信息，暴露为一个 MCP 工具：

```text
query_tracking(tracking_no: str)
```

本项目更适合：

- 本地低频查询
- 调试和学习 MCP 工具开发
- 作为后续快递查询自动化的基础版本

本项目不面向：

- 商业高并发接口
- 批量抓取
- 代理池、验证码绕过、登录绕过、指纹伪装等规避方案

## 当前状态

- 已支持通过百度结果页提取部分非顺丰快递的物流摘要
- 已提供本地 STDIO MCP Server
- 已提供手动调试脚本和最小单元测试

## 重要限制

### 顺丰当前不支持

顺丰快递在百度结果页中通常还需要补充手机尾号校验，和其他快递的页面逻辑不同。

因此当前版本：

- 不支持稳定查询顺丰快递
- 不会尝试绕过手机尾号校验
- 建议把顺丰单号直接视为当前版本的已知限制

后续如果继续完善，可以单独为顺丰增加一套输入模型和查询流程，例如：

- 增加 `phone_last4` 入参
- 针对顺丰卡片做独立页面识别和提取逻辑
- 在工具 schema 中区分普通快递与顺丰快递的查询参数

## 功能概览

- 本地 STDIO MCP Server
- 暴露 `query_tracking` 工具
- Playwright 异步访问百度搜索结果页
- 单号格式校验
- 页面稳定等待
- 提取快递公司、最新状态、最新时间、最近几条轨迹
- 进程内短 TTL 缓存
- 页面解析失败时保存截图、文本片段和元信息
- 基础日志
- 文本解析单元测试
- 手动 E2E 调试脚本
- MCP 联调脚本

## 项目结构

```text
.
├── AGENTS.md
├── README.md
├── mcp_server.py
├── pyproject.toml
├── requirements.txt
├── scripts
│   ├── debug_query.py
│   └── mcp_stdio_call.py
├── tests
│   └── test_parser.py
└── tracking_mcp
    ├── __init__.py
    ├── app.py
    ├── cache.py
    ├── config.py
    ├── debug_artifacts.py
    ├── logging_utils.py
    ├── models.py
    ├── business
    │   ├── baidu_client.py
    │   ├── parser.py
    │   ├── service.py
    │   ├── text_utils.py
    │   └── validation.py
    └── mcp
        ├── schema.py
        ├── server.py
        ├── stdio.py
        └── tools.py
```

## 环境要求

- Python 3.9 及以上
- 本机可正常启动 Chromium
- 本机网络可访问百度搜索结果页

## 安装

### 1. 创建虚拟环境

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

或者：

```bash
pip install -e .
```

### 3. 安装 Playwright 浏览器

```bash
python -m playwright install chromium
```

## 启动方式

### 直接启动 MCP Server

```bash
python -m tracking_mcp.mcp.server
```

或者：

```bash
python mcp_server.py
```

安装后也可以直接执行：

```bash
tracking-mcp-server
```

说明：

- 服务使用 STDIO 进行 MCP 通信
- STDIO 按 MCP 官方常见形式使用“一行一个 JSON 消息”
- 兼容旧的 `Content-Length` 调试请求，但默认输出不再使用该分帧方式
- 日志会写入项目根目录下的 `logs/tracking_mcp.log`
- 失败调试产物会写入项目根目录下的 `debug_artifacts/`
- 不要把普通调试信息打印到标准输出，否则会污染 MCP 协议流
- 接入 Cherry Studio 等客户端时，不需要先手动运行服务进程，客户端会自行拉起

## 工具定义

### `query_tracking`

输入：

```json
{
  "tracking_no": "YT8860548256557"
}
```

返回字段至少包含：

- `ok`
- `status`
- `source`
- `tracking_no`
- `carrier`
- `latest`
- `timeline`
- `raw_snippet`
- `message`
- `error`

返回示例：

```json
{
  "ok": true,
  "status": "success",
  "source": "baidu_search_result_page",
  "tracking_no": "YT88605482XX557",
  "carrier": "圆通速递",
  "latest": {
    "time": "2026-04-20 下午03:58:35",
    "status": "您的快件已到达[代收点][南昌大学27栋拼多多驿站]",
    "detail": "请及时取件"
  },
  "timeline": [
    {
      "time": "2026-04-20 下午03:58:35",
      "status": "您的快件已到达[代收点][南昌大学27栋拼多多驿站]",
      "detail": "请及时取件"
    }
  ],
  "raw_snippet": "页面可见文本片段",
  "message": "已提取到百度页中的物流摘要信息。",
  "error": null
}
```

## 本地调试

### 直接调业务逻辑

```bash
python scripts/debug_query.py 你的快递单号
```

如果你想看浏览器界面：

```bash
python scripts/debug_query.py 你的快递单号 --headed
```

### 联调 MCP 工具

```bash
python scripts/mcp_stdio_call.py 你的快递单号
```

这个脚本会自动完成：

- `initialize`
- `tools/list`
- `tools/call`

## 测试

运行解析层单元测试：

```bash
python -m unittest discover -s tests -v
```

当前不提供依赖公网稳定性的自动化 E2E 测试。真实查询建议通过手动调试脚本验证。

## 常用环境变量

```bash
export TRACKING_MCP_TIMEOUT_MS=15000
export TRACKING_MCP_SETTLE_TIMEOUT_MS=10000
export TRACKING_MCP_SETTLE_DELAY_MS=1500
export TRACKING_MCP_SETTLE_POLL_INTERVAL_MS=500
export TRACKING_MCP_STABLE_ROUNDS_REQUIRED=2
export TRACKING_MCP_CACHE_TTL_SECONDS=300
export TRACKING_MCP_HEADLESS=0
export TRACKING_MCP_LOG_LEVEL=INFO
export TRACKING_MCP_STDERR_LOG_ENABLED=0
export TRACKING_MCP_DEBUG_DIR=debug_artifacts
export TRACKING_MCP_SEARCH_SUFFIX=
```

说明：

- 默认直接搜索“单号本身”
- 默认不会自动追加“快递单号”
- 页面会轮询正文文本，尽量等到页面稳定或出现物流关键词后再解析
- 默认不向标准错误输出日志，更适合 Cherry Studio 等 GUI MCP 客户端
- 如果你想在终端里直接看运行日志，可以设 `TRACKING_MCP_STDERR_LOG_ENABLED=1`

## 人工验证建议

建议按这个顺序验证：

1. 先跑单元测试
2. 再用 `debug_query.py` 直接看业务返回
3. 最后用 `mcp_stdio_call.py` 验证 MCP 协议层

如果查询失败，可以检查：

- `logs/tracking_mcp.log`
- `debug_artifacts/` 下生成的截图和文本片段

## 已知限制

- 百度搜索结果页不是稳定 API，页面结构可能变化
- 部分快递单号可能没有公开物流摘要，解析会失败
- 百度可能返回验证码页、安全验证页或异常页
- 当前解析基于启发式规则，不保证覆盖所有页面样式
- 当前缓存为进程内缓存，服务重启后不会保留
- 顺丰当前不支持，原因是通常需要手机尾号参与查询

## 后续改进方向

1. 为顺丰增加 `phone_last4` 等额外参数，并做独立查询流程
2. 增强 DOM 结构识别，而不只依赖全文本启发式解析
3. 增加持久化缓存和更细粒度的调试开关
