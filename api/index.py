"""
LINE Bot Webhook Handler - Vercel Serverless Function
Uses line-bot-sdk v3 with Flask for handling LINE Messaging API webhooks.
"""

import os
import logging

from flask import Flask, request, abort

from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import (
    Configuration,
    ApiClient,
    MessagingApi,
    ReplyMessageRequest,
    TextMessage,
)
from linebot.v3.webhooks import (
    MessageEvent,
    TextMessageContent,
    FollowEvent,
    UnfollowEvent,
)

# ---------------------------------------------------------------------------
# App & LINE SDK setup
# ---------------------------------------------------------------------------
app = Flask(__name__)

# 從 Vercel 環境變數讀取（部署後在 Vercel Dashboard 設定）
configuration = Configuration(
    access_token=os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")
)
handler = WebhookHandler(os.getenv("LINE_CHANNEL_SECRET", ""))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/", methods=["GET"])
def home():
    """Health-check endpoint."""
    return "LINE Bot is running! 🤖"


@app.route("/api/webhook", methods=["POST"])
def webhook():
    """LINE platform 會將事件 POST 到這個 endpoint。"""
    signature = request.headers.get("X-Line-Signature", "")
    body = request.get_data(as_text=True)
    logger.info("Received webhook body: %s", body)

    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        logger.warning("Invalid signature. Check your channel access token / channel secret.")
        abort(400)

    return "OK"


# ---------------------------------------------------------------------------
# Event handlers
# ---------------------------------------------------------------------------

@handler.add(MessageEvent, message=TextMessageContent)
def handle_text_message(event):
    """收到文字訊息時回覆（Echo Bot 範例）。"""
    user_text = event.message.text
    logger.info("User said: %s", user_text)

    # ── 在這裡加入你的邏輯 ──
    reply_text = user_text  # 預設 echo

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        line_bot_api.reply_message_with_http_info(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text=reply_text)],
            )
        )


@handler.add(FollowEvent)
def handle_follow(event):
    """使用者加入好友時的歡迎訊息。"""
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        line_bot_api.reply_message_with_http_info(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text="歡迎加入！有什麼可以幫你的嗎？ 😊")],
            )
        )


@handler.add(UnfollowEvent)
def handle_unfollow(event):
    """使用者封鎖 Bot 時記錄。"""
    logger.info("User unfollowed: %s", event.source.user_id)


# ---------------------------------------------------------------------------
# Local development
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
