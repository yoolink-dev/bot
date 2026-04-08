"""
LINE Bot Webhook Handler - Vercel Serverless Function
Uses line-bot-sdk v3 with Flask for handling LINE Messaging API webhooks.

Access Control:
  - ALLOWED_USER_IDS:   逗號分隔的 user ID 白名單（空 = 不限制用戶）
  - ALLOWED_GROUP_IDS:  逗號分隔的 group/room ID 白名單（空 = 不限制群組）
  - COMMAND_PREFIX:     指令前綴，例如 "!" 或 "/"（空 = 所有訊息都處理）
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
# Access Control 設定（從環境變數讀取）
# ---------------------------------------------------------------------------

def _parse_csv_env(key: str) -> set[str]:
    """將逗號分隔的環境變數解析成 set，空值回傳空 set。"""
    raw = os.getenv(key, "").strip()
    if not raw:
        return set()
    return {item.strip() for item in raw.split(",") if item.strip()}

# 白名單 — 空 set 代表「不限制」
ALLOWED_USER_IDS: set[str] = _parse_csv_env("ALLOWED_USER_IDS")
ALLOWED_GROUP_IDS: set[str] = _parse_csv_env("ALLOWED_GROUP_IDS")

# 指令前綴 — 空字串代表「所有訊息都處理」
COMMAND_PREFIX: str = os.getenv("COMMAND_PREFIX", "").strip()

# ---------------------------------------------------------------------------
# Helper: 存取控制判斷
# ---------------------------------------------------------------------------

def _get_source_ids(event) -> tuple[str, str | None]:
    """
    從 event.source 取得 user_id 與 group/room id。
    回傳 (user_id, context_id)
      - 1:1 聊天: context_id = None
      - 群組:     context_id = group_id
      - 聊天室:   context_id = room_id
    """
    source = event.source
    user_id = getattr(source, "user_id", None) or ""
    group_id = getattr(source, "group_id", None)   # GroupSource
    room_id = getattr(source, "room_id", None)      # RoomSource
    context_id = group_id or room_id
    return user_id, context_id


def is_authorized(event) -> bool:
    """
    檢查這個事件是否通過存取控制。

    規則（AND 邏輯 — 全部條件都要通過）：
      1. 若 ALLOWED_USER_IDS 有設定 → user_id 必須在白名單內
      2. 若 ALLOWED_GROUP_IDS 有設定 → group/room id 必須在白名單內
         （1:1 聊天不受群組白名單限制）
    """
    user_id, context_id = _get_source_ids(event)

    # 檢查用戶白名單
    if ALLOWED_USER_IDS and user_id not in ALLOWED_USER_IDS:
        logger.debug("User %s not in ALLOWED_USER_IDS, skipping.", user_id)
        return False

    # 檢查群組白名單（只在群組/聊天室訊息時檢查）
    if ALLOWED_GROUP_IDS and context_id is not None:
        if context_id not in ALLOWED_GROUP_IDS:
            logger.debug("Group/Room %s not in ALLOWED_GROUP_IDS, skipping.", context_id)
            return False

    return True


def parse_command(text: str) -> str | None:
    """
    如果有設定 COMMAND_PREFIX，檢查訊息是否以該前綴開頭。

    回傳值：
      - 有設定 prefix 且匹配 → 回傳去掉前綴後的內容
      - 有設定 prefix 但不匹配 → 回傳 None（代表應該忽略）
      - 沒設定 prefix → 回傳原始文字
    """
    if not COMMAND_PREFIX:
        return text  # 沒設前綴，全部處理

    if text.startswith(COMMAND_PREFIX):
        return text[len(COMMAND_PREFIX):].strip()

    return None  # 不匹配前綴，忽略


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
    """收到文字訊息時，先過存取控制，再回覆。"""
    user_id, context_id = _get_source_ids(event)
    user_text = event.message.text
    logger.info("Message from user=%s context=%s: %s", user_id, context_id, user_text)

    # ── 1. 存取控制：是否為授權的用戶/群組 ──
    if not is_authorized(event):
        logger.info("Unauthorized access, ignoring.")
        return

    # ── 2. 指令前綴過濾 ──
    command_text = parse_command(user_text)
    if command_text is None:
        # 訊息不是以指令前綴開頭，靜默忽略
        logger.info("Message does not match COMMAND_PREFIX '%s', ignoring.", COMMAND_PREFIX)
        return

    # ── 3. 業務邏輯（在這裡擴充你的功能）──
    reply_text = command_text  # 預設 echo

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
