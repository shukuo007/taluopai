# AI 塔罗牌占卜

一个基于 Python 和 Streamlit 的可视化塔罗牌占卜程序。用户输入问题、选择牌阵后，程序会随机抽取 Rider-Waite-Smith 塔罗牌，展示牌面图片、牌名、正逆位、关键词和含义，并调用 DeepSeek / OpenAI 兼容格式的大模型 API 生成中文解读。

## 功能特点

- 支持单张牌占卜。
- 支持三张牌占卜：过去 / 现在 / 未来。
- 支持三张牌占卜：问题 / 阻碍 / 建议。
- 支持正位 / 逆位随机抽取，也可以关闭逆位。
- 内置完整 78 张 Rider-Waite-Smith 塔罗牌中文数据。
- 可从公开资源自动下载牌面图片。
- 默认使用 DeepSeek API，也兼容 OpenAI 风格 API，可通过环境变量替换模型、Base URL。
- 未配置 API Key 或 API 调用失败时，会自动返回本地 fallback 解读。

## 安装方法

```bash
cd tarot_ai_app
pip install -r requirements.txt
```

建议使用 Python 3.10 或更高版本。

## 下载塔罗牌图片

项目内置下载脚本，会根据 `data/tarot_cards.json` 中每张牌的 `image` 和 `source_url` 字段下载图片到 `assets/cards/`。

```bash
python scripts/download_cards.py
```

如果 Wikimedia 返回 `429 Too many requests`，说明请求过快被临时限流。脚本支持断点续跑，已下载的图片会自动跳过。可以等待几分钟后用更慢的速度重试：

```bash
python scripts/download_cards.py --delay 5 --retries 6
```

如果仍然触发 429，可以把 `--delay` 调到 `8` 或 `10`，稍后再次运行即可。

脚本行为：

- 自动创建 `assets/cards/` 目录。
- 图片已存在时自动跳过。
- 下载失败时会自动重试，遇到 429 会等待后继续。
- 结束后输出下载成功、已跳过和失败数量。

## 配置环境变量

复制示例文件：

```bash
cp .env.example .env
```

编辑 `.env`：

```env
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=your_deepseek_api_key_here
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
DEEPSEEK_THINKING_ENABLED=false
DEEPSEEK_REASONING_EFFORT=medium

OPENAI_API_KEY=your_openai_api_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
```

默认配置会使用 DeepSeek。你只需要把 `DEEPSEEK_API_KEY` 换成自己的 Key 即可。

如果想使用 `deepseek-v4-pro` 的思考模式，可以这样配置：

```env
DEEPSEEK_MODEL=deepseek-v4-pro
DEEPSEEK_THINKING_ENABLED=true
DEEPSEEK_REASONING_EFFORT=high
```

如果想切回 OpenAI，把 `LLM_PROVIDER` 改成 `openai`，再配置 `OPENAI_API_KEY`、`OPENAI_BASE_URL` 和 `OPENAI_MODEL`。

如果不配置 API Key，程序仍可运行，并展示本地模拟解读。

## 运行程序

```bash
streamlit run app.py
```

打开 Streamlit 显示的本地地址后，在页面中输入问题、选择牌阵并点击“洗牌 / 开始选牌”。

当前抽牌流程是：

1. 输入问题。
2. 在侧边栏选择牌阵和是否允许逆位。
3. 点击“洗牌 / 开始选牌”。
4. 页面会显示 1 到 78 的牌背编号。
5. 直接点击你想选择的编号。单张牌点 1 个数字，三张牌点 3 个数字。
6. 点击“确认抽牌并生成解读”。

牌背编号对应的是本次洗牌后的随机顺序，点击编号前不会暴露真实牌面。选中的编号会显示 `✓`，再次点击可取消选择。

## DeepSeek 配置排查

如果页面显示“尚未检测到 `DEEPSEEK_API_KEY`”，通常是 `.env` 文件没有放在项目根目录，或者变量名写错了。

请确认文件路径是：

```text
tarot_ai_app/.env
```

并且 `.env` 中包含：

```env
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=你的_deepseek_api_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
```

页面侧边栏的“AI 配置状态”会显示当前读取到的 provider、model、base_url、Key 变量名、`.env` 是否存在，以及是否读取到 Streamlit Secrets。它不会显示完整 API Key。

## 部署到 Streamlit Community Cloud

这是最简单的公开部署方式，适合让其他人直接通过 URL 访问。

1. 确认本地可以运行：

```bash
streamlit run app.py
```

2. 确认图片资源已准备好：

```bash
python scripts/download_cards.py --delay 5 --retries 6
find assets/cards -type f | wc -l
```

建议把 `assets/cards/` 中下载好的牌面图片提交到 GitHub。否则部署后如果云端没有这些图片，页面会显示图片占位提示。

3. 初始化 Git 并提交代码：

```bash
git init
git add .
git commit -m "Initial tarot app"
```

`.env` 和 `.streamlit/secrets.toml` 已经写入 `.gitignore`，不要提交真实 API Key。

4. 在 GitHub 创建一个仓库，把项目推上去：

```bash
git remote add origin https://github.com/你的用户名/你的仓库名.git
git branch -M main
git push -u origin main
```

5. 打开 Streamlit Community Cloud：

```text
https://share.streamlit.io
```

选择 GitHub 仓库，入口文件填：

```text
app.py
```

Python 版本建议选择 `3.11` 或 `3.12`。

6. 在 Advanced settings 的 Secrets 中粘贴：

```toml
LLM_PROVIDER = "deepseek"
DEEPSEEK_API_KEY = "你的_deepseek_api_key"
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-v4-flash"
DEEPSEEK_THINKING_ENABLED = "false"
DEEPSEEK_REASONING_EFFORT = "medium"
```

部署完成后，Streamlit 会给你一个 `https://xxx.streamlit.app` 的公开地址，把这个地址发给别人即可。

## Docker 部署

如果你要部署到 Render、Railway、Fly.io、云服务器或自己的 VPS，可以使用项目内置的 `Dockerfile`。

本地构建并运行：

```bash
docker build -t tarot-ai-app .
docker run -d \
  --name tarot-ai-app \
  -p 8501:8501 \
  --env-file .env \
  tarot-ai-app
```

访问：

```text
http://服务器IP:8501
```

部署到云平台时，把这些环境变量配置到平台的 Environment Variables / Secrets 中：

```env
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=你的_deepseek_api_key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-v4-flash
DEEPSEEK_THINKING_ENABLED=false
DEEPSEEK_REASONING_EFFORT=medium
```

Dockerfile 会自动使用平台提供的 `PORT`，没有 `PORT` 时默认使用 `8501`。

## 项目结构

```text
tarot_ai_app/
├── app.py
├── Dockerfile
├── requirements.txt
├── .env.example
├── .gitignore
├── .dockerignore
├── README.md
├── .streamlit/
│   ├── config.toml
│   └── secrets.toml.example
├── data/
│   └── tarot_cards.json
├── assets/
│   └── cards/
├── scripts/
│   └── download_cards.py
└── tarot/
    ├── __init__.py
    ├── deck.py
    ├── spread.py
    ├── llm_client.py
    └── prompts.py
```

核心模块说明：

- `tarot/deck.py`：牌组加载、洗牌、抽牌、正逆位逻辑。
- `tarot/spread.py`：牌阵定义与查询。
- `tarot/prompts.py`：大模型解读 prompt。
- `tarot/llm_client.py`：DeepSeek / OpenAI 兼容格式 API 调用与 fallback 解读。
- `scripts/download_cards.py`：塔罗牌图片下载脚本。

## 版权与免责声明

本项目的牌面图片下载地址指向 Wikimedia Commons 等公开资源中的 Rider-Waite-Smith 牌面文件。Rider-Waite-Smith 原始牌面通常被认为在美国、英国等地区属于公共领域，但不同地区的版权期限、不同扫描版本、再上色版本或整理数据集可能存在授权差异。

如果你将本项目用于商业用途、公开发行或再分发，请自行确认图片来源、授权状态和适用地区的版权要求。

塔罗解读仅作为自我反思和娱乐参考，不应替代现实决策，也不应替代医疗、法律、投资等专业建议。
