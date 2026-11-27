# Agentic Resume

面向 HR 的本地简历知识库问答系统。后端使用 FastAPI + SQLite + 中文 BM25 检索，前端使用 Vue 3；Agent 通过 OpenAI 兼容接口的原生 Tools / Function Calling 查询简历，并返回经过后端验证的原文引用。

## 已实现

- PDF / DOCX 上传、文本解析、结构化候选人列表和原文件下载
- 中文、英文混合关键词与技能同义词检索
- 最多 5 轮工具调用的简历问答 Agent
- 真实来源校验、引用卡片、原文定位、PDF 预览
- 对话历史保存和最近 8 条消息上下文
- 8 份完全虚构的中文示例简历（4 PDF + 4 DOCX）
- 39 项后端测试、12 项前端测试；自动化测试不调用付费模型

## 快速开始（Windows / PowerShell）

### 1. 安装依赖

在项目根目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e "backend[test]"
Copy-Item .env.example .env
cd frontend
npm install
cd ..
```

要求 Python 3.11+ 和 Node.js 20.19+（推荐当前 LTS）。

### 2. 配置模型

编辑根目录 `.env`：

```dotenv
MODEL_BASE_URL=https://your-openai-compatible-endpoint/v1
MODEL_API_KEY=your-secret-key
MODEL_NAME=your-model-name
FRONTEND_ORIGIN=http://localhost:5173
DATA_DIR=data
```

接口必须兼容 OpenAI Chat Completions，并支持原生 Tools / Function Calling。API key 仅由后端读取，不会发送到浏览器。未配置模型时，简历上传、检索列表和文件预览仍可使用，聊天会显示配置提示。

### 3. 初始化并启动

```powershell
.\.venv\Scripts\python.exe backend\scripts\init_data.py
.\start-dev.bat
```

双击 `start-dev.bat`，或在 PowerShell 中运行 `.\start-dev.bat`。启动脚本会在后台运行服务，并避免重复启动已运行的服务，然后显示：

- 前端：http://127.0.0.1:5173
- 后端文档：http://127.0.0.1:8000/docs

也可以分别启动：

```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

```powershell
cd frontend
npm run dev
```

示例源文件位于 `data/samples/`，上传后的原文件位于 `data/resumes/`。重复执行初始化不会重复导入。示例均标注“虚构演示数据”。

## 使用方式

1. 在左侧按姓名、岗位或技能筛选候选人。
2. 点击“＋”上传 PDF 或 DOCX；文件不能超过 10 MB。
3. 在右侧询问“谁有 FastAPI 项目经验？”、“介绍陈宇的教育背景”。
4. 点击答案下的引用卡片，查看候选人详情和对应原文。
5. 使用“新建对话”清空当前上下文；刷新页面会恢复已保存的对话。

## 测试与构建

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -v
npm run test --prefix frontend -- --run
npm run build --prefix frontend
.\.venv\Scripts\python.exe backend\scripts\smoke_check.py
```

`smoke_check.py` 使用临时数据库、真实 API 路由和脚本化模型响应，验证 8 份示例初始化、带引用问答以及 PDF/DOCX 上传，不消耗真实模型额度。

## API

- `GET /api/health`
- `GET /api/candidates?keyword=...`
- `GET /api/candidates/{id}`
- `POST /api/resumes`
- `GET /api/resumes/{id}/file`
- `POST /api/conversations`
- `GET /api/conversations/{id}`
- `POST /api/chat`

## 第一版边界

- 单 HR、本地使用，无登录和权限系统；不要直接暴露到公网。
- 仅支持可提取文本的 PDF 和 DOCX，不支持旧版 `.doc` 或扫描件 OCR。
- 一份唯一文件对应一名候选人；同一人的不同版本不会自动合并。
- DOCX 显示解析文本并提供原文件下载，PDF 使用浏览器内预览。
- 使用关键词/BM25，而非向量语义检索；近义表达召回能力有限。
- 普通请求/响应，不提供流式输出。

真实简历包含敏感个人信息，请妥善保护 `data/` 和 `.env`。两者均已被 `.gitignore` 排除。

## 停止服务

双击 `stop-dev.bat`，或执行：

```powershell
.\stop-dev.bat
```

停止脚本只会匹配并停止当前项目的 FastAPI/Vue 进程，不会直接按端口结束其他程序。
