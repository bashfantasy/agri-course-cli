"""Telegram Bot 訊息發送模組"""

import asyncio
import logging

from telegram import Bot
from telegram.constants import ParseMode

from agri_course.models import Course, CourseDetail

logger = logging.getLogger(__name__)

# 課程明細頁面 URL 範本
DETAIL_URL_TEMPLATE = (
    "https://pesticide.aphia.gov.tw/information/Class/ClassContent/?CA_NO={course_no}"
)


def _build_message(course: Course, detail: CourseDetail | None) -> str:
    """
    組合格式化的課程通知訊息。
    若有明細資料則包含聯絡人與上課地點等詳細資訊，
    否則僅顯示清單頁的基本資料。
    """
    detail_url = DETAIL_URL_TEMPLATE.format(course_no=course.course_no)

    lines = [
        "📚 <b>新課程通知</b>",
        "",
        f"📋 課程名稱: {_escape(course.class_name)}",
        f"📅 舉辦日期: {_escape(course.class_date)}",
    ]

    if detail:
        lines.extend([
            f"📍 上課地點: {_escape(detail.location)}",
            f"🏢 辦理單位: {_escape(detail.organizer)}",
            f"⏱ 認證時數: {_escape(detail.credit_hours)}",
            f"👤 聯絡人: {_escape(detail.contact_name)}",
            f"📞 電話: {_escape(detail.contact_phone)}",
            f"📧 Email: {_escape(detail.contact_email)}",
            f"📝 報名截止: {_escape(detail.reg_deadline)}",
            f"👥 人數上限: {_escape(detail.max_enroll)}",
            f"📌 報名資格: {_escape(detail.eligibility)}",
        ])
    else:
        # 沒有明細時使用清單頁的基本資料
        lines.extend([
            f"🏢 辦理單位: {_escape(course.organizer)}",
            f"⏱ 認證時數: {_escape(course.credit_hours)}",
            f"👥 人數上限: {course.max_enroll}",
            f"📌 報名資格: {_escape(course.eligibility)}",
        ])

    lines.extend([
        "",
        f'🔗 <a href="{detail_url}">查看詳細資訊</a>',
    ])

    return "\n".join(lines)


def _escape(text: str) -> str:
    """轉義 HTML 特殊字元，避免 Telegram 訊息解析錯誤"""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


async def _send_message(
    bot_token: str,
    chat_id: str,
    text: str,
) -> bool:
    """非同步發送 Telegram 訊息"""
    bot = Bot(token=bot_token)
    try:
        await bot.send_message(
            chat_id=chat_id,
            text=text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        return True
    except Exception as e:
        logger.error("Telegram 訊息發送失敗：%s", e)
        return False


def send_course_notification(
    bot_token: str,
    chat_id: str,
    course: Course,
    detail: CourseDetail | None,
) -> bool:
    """
    發送課程通知至 Telegram Bot。
    封裝 async API 為同步呼叫，方便 CLI 使用。
    回傳 True 表示發送成功，False 表示失敗。
    """
    message = _build_message(course, detail)

    try:
        result = asyncio.run(_send_message(bot_token, chat_id, message))
        if result:
            logger.info("已發送課程 %s 通知", course.course_no)
        return result
    except Exception as e:
        logger.error("發送課程 %s 通知時發生錯誤：%s", course.course_no, e)
        return False
