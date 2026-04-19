"""農藥管理人員訓練課程 CLI 工具"""

import logging
import os
import sys

import click
from dotenv import load_dotenv

from agri_course.database import (
    get_existing_detail_ids,
    get_unnotified_courses,
    init_db,
    list_courses,
    mark_as_notified,
    upsert_course,
    upsert_course_detail,
    is_course_notified,
)
from agri_course.scraper import fetch_course_detail, fetch_course_list
from agri_course.telegram import send_course_notification

# 設定 logging 格式
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@click.group()
def cli() -> None:
    """農藥管理人員訓練課程爬蟲與通知工具"""
    load_dotenv()
    init_db()


@cli.command()
def scrape() -> None:
    """爬取課程清單與明細，儲存至資料庫"""
    _do_scrape()


@cli.command()
def notify() -> None:
    """發送未通知的課程訊息至 Telegram Bot"""
    _do_notify()


@cli.command(name="list")
def list_cmd() -> None:
    """查詢並顯示資料庫中的課程清單"""
    courses = list_courses()

    if not courses:
        click.echo("資料庫中沒有課程資料，請先執行 scrape 命令。")
        return

    click.echo(f"\n共 {len(courses)} 筆課程：\n")
    click.echo(
        f"{'編號':<6} {'日期':<12} {'時數':<6} {'已通知':<6} {'課程名稱'}"
    )
    click.echo("-" * 80)

    for course in courses:
        notified_mark = "✓" if is_course_notified(course.course_no) else ""
        # 課程名稱過長時截斷顯示
        name = course.class_name
        if len(name) > 40:
            name = name[:37] + "..."
        click.echo(
            f"{course.course_no:<6} "
            f"{course.class_date:<12} "
            f"{course.credit_hours:<6} "
            f"{notified_mark:<6} "
            f"{name}"
        )

    click.echo("")


@cli.command()
def run() -> None:
    """一次執行爬取與通知（適合排程使用）"""
    _do_scrape()
    _do_notify()


def _do_scrape() -> None:
    """爬取邏輯：抓清單 → 存入 DB → 對新課程抓明細"""
    click.echo("開始爬取課程清單...")

    try:
        courses = fetch_course_list()
    except Exception as e:
        logger.error("爬取課程清單失敗：%s", e)
        click.echo(f"❌ 爬取課程清單失敗：{e}")
        sys.exit(1)

    # 存入課程清單
    for course in courses:
        upsert_course(course)
    click.echo(f"✅ 已更新 {len(courses)} 筆課程清單")

    # 只對資料庫中尚無明細的課程抓取明細頁面
    existing_ids = get_existing_detail_ids()
    new_courses = [c for c in courses if c.course_no not in existing_ids]

    if not new_courses:
        click.echo("沒有新課程需要抓取明細。")
        return

    click.echo(f"發現 {len(new_courses)} 筆新課程，開始抓取明細...")
    success_count = 0
    fail_count = 0

    for course in new_courses:
        detail = fetch_course_detail(course.course_no)
        if detail:
            upsert_course_detail(detail)
            success_count += 1
            click.echo(f"  ✓ {course.course_no}: {course.class_name}")
        else:
            fail_count += 1
            click.echo(f"  ✗ {course.course_no}: 抓取明細失敗")

    click.echo(f"✅ 明細抓取完成：成功 {success_count} 筆，失敗 {fail_count} 筆")


def _do_notify() -> None:
    """通知邏輯：查詢未通知課程 → 發送 Telegram → 標記已通知"""
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "")

    if not bot_token or not chat_id:
        click.echo("❌ 缺少 Telegram 設定，請在 .env 中設定：")
        click.echo("   TELEGRAM_BOT_TOKEN=your_token")
        click.echo("   TELEGRAM_CHAT_ID=your_chat_id")
        sys.exit(1)

    unnotified = get_unnotified_courses()

    if not unnotified:
        click.echo("沒有需要通知的新課程。")
        return

    click.echo(f"發現 {len(unnotified)} 筆未通知的課程，開始發送 Telegram 訊息...")
    success_count = 0
    fail_count = 0

    for course, detail in unnotified:
        ok = send_course_notification(bot_token, chat_id, course, detail)
        if ok:
            # 僅在成功發送後才標記為已通知
            mark_as_notified(course.course_no)
            success_count += 1
            click.echo(f"  ✓ {course.course_no}: {course.class_name}")
        else:
            fail_count += 1
            click.echo(f"  ✗ {course.course_no}: 發送失敗")

    click.echo(f"✅ 通知完成：成功 {success_count} 筆，失敗 {fail_count} 筆")


if __name__ == "__main__":
    cli()
