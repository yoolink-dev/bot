# LINE Bot (Vercel + Python)

使用 Python Flask + LINE Bot SDK v3 建立的 LINE Messaging API 機器人，部署在 Vercel Serverless Functions 上。

## 專案結構

```
bot/
├── api/
│   └── index.py          # Vercel serverless function 入口 & LINE webhook handler
├── requirements.txt      # Python 依賴套件
├── vercel.json           # Vercel 路由 & 建置設定
├── .env.example          # 環境變數範本
├── .gitignore
└── README.md
```

## 快速開始

### 1. LINE Developers Console 設定

1. 前往 [LINE Developers Console](https://developers.line.biz/console/)
2. 建立一個 **Messaging API Channel**
3. 記下以下資訊：
   - **Channel Secret**（在 Basic Settings 頁面）
   - **Channel Access Token**（在 Messaging API 頁面，點 Issue 產生）

### 2. 部署到 Vercel

#### 方法 A：透過 GitHub（推薦）

1. 將此專案推送到你的 GitHub repo：
   ```bash
   cd bot
   git init
   git add .
   git commit -m "Initial LINE bot"
   git remote add origin https://github.com/<你的帳號>/<repo名稱>.git
   git push -u origin main
   ```

2. 到 [Vercel Dashboard](https://vercel.com/dashboard) → **Add New Project**
3. Import 你的 GitHub repo
4. 在 **Environment Variables** 加入：
   | Name                        | Value               |
   | --------------------------- | ------------------- |
   | `LINE_CHANNEL_ACCESS_TOKEN` | 你的 Channel Access Token |
   | `LINE_CHANNEL_SECRET`       | 你的 Channel Secret       |
5. 按 **Deploy**

#### 方法 B：Vercel CLI

```bash
npm i -g vercel
cd bot
vercel --prod
```
部署時設定環境變數：
```bash
vercel env add LINE_CHANNEL_ACCESS_TOKEN
vercel env add LINE_CHANNEL_SECRET
```

### 3. 設定自訂域名

1. 在 Vercel Dashboard → 你的專案 → **Settings** → **Domains**
2. 新增你的自訂域名（例如 `bot.yourdomain.com`）
3. 根據 Vercel 指示在你的 DNS 設定 CNAME 或 A 記錄

### 4. 設定 LINE Webhook URL

1. 回到 [LINE Developers Console](https://developers.line.biz/console/)
2. 進入你的 Channel → **Messaging API** 頁面
3. 設定 **Webhook URL** 為：
   ```
   https://你的域名/api/webhook
   ```
   例如：`https://bot.yourdomain.com/api/webhook`
4. 開啟 **Use webhook**
5. （建議）關閉 **Auto-reply messages**

### 5. 測試

用手機掃描 LINE Channel 的 QR Code 加入好友，發送任意文字訊息，Bot 會回覆相同的文字（Echo Bot）。

## 本地開發

```bash
# 安裝依賴
pip install -r requirements.txt

# 設定環境變數
cp .env.example .env
# 編輯 .env 填入你的 LINE credentials

# 啟動
python api/index.py
```

本地開發時可搭配 [ngrok](https://ngrok.com/) 將 localhost 暴露到公網：
```bash
ngrok http 5000
```
然後將 ngrok 提供的 URL（如 `https://xxxx.ngrok.io/api/webhook`）設為 LINE 的 Webhook URL。

## 擴充功能

在 `api/index.py` 的 `handle_text_message` 函式中加入你的業務邏輯：

```python
@handler.add(MessageEvent, message=TextMessageContent)
def handle_text_message(event):
    user_text = event.message.text

    if user_text == "你好":
        reply_text = "嗨！很高興見到你 👋"
    elif user_text == "幫助":
        reply_text = "我可以幫你做很多事情！"
    else:
        reply_text = f"你說了：{user_text}"

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        line_bot_api.reply_message_with_http_info(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text=reply_text)],
            )
        )
```

## 注意事項

- Vercel Serverless Function 是無狀態的，如需儲存資料請使用外部資料庫
- Hobby Plan 的 Function 最長執行時間為 10 秒
- 環境變數**絕對不要**提交到 Git，請使用 Vercel Dashboard 設定
