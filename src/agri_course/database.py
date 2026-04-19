"""SQLite 資料庫操作模組"""

import logging
import sqlite3
from pathlib import Path

from agri_course.models import Course, CourseDetail

logger = logging.getLogger(__name__)

# NOTE: 資料庫路徑相對於工作目錄，部署時確保在專案根目錄執行
DB_PATH = Path("data/courses.db")

# 建立 courses 表：存放課程清單資料，notified 用於追蹤是否已發送 Telegram 通知
_CREATE_COURSES_TABLE = """
CREATE TABLE IF NOT EXISTS courses (
    course_no    TEXT PRIMARY KEY,
    class_date   TEXT,
    class_name   TEXT,
    credit_hours TEXT,
    district     TEXT,
    organizer    TEXT,
    status       TEXT,
    max_enroll   INTEGER,
    curr_enroll  INTEGER,
    eligibility  TEXT,
    notified     INTEGER DEFAULT 0,
    created_at   TEXT DEFAULT (datetime('now', 'localtime')),
    updated_at   TEXT DEFAULT (datetime('now', 'localtime'))
);
"""

# 建立 course_details 表：存放課程明細（聯絡人、上課地點等）
_CREATE_DETAILS_TABLE = """
CREATE TABLE IF NOT EXISTS course_details (
    course_no         TEXT PRIMARY KEY,
    organizer         TEXT,
    class_date        TEXT,
    class_hours       TEXT,
    location          TEXT,
    contact_name      TEXT,
    contact_phone     TEXT,
    contact_email     TEXT,
    reg_deadline      TEXT,
    max_enroll        TEXT,
    eligibility       TEXT,
    course_content    TEXT,
    approval_status   TEXT,
    credit_hours      TEXT,
    is_gov_training   TEXT,
    created_at        TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (course_no) REFERENCES courses(course_no)
);
"""


def _get_connection() -> sqlite3.Connection:
    """取得資料庫連線，啟用 WAL 模式以提升併發效能"""
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """
    初始化資料庫：建立目錄與資料表。
    使用 IF NOT EXISTS 確保冪等性，可重複呼叫。
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = _get_connection()
    try:
        conn.execute(_CREATE_COURSES_TABLE)
        conn.execute(_CREATE_DETAILS_TABLE)
        conn.commit()
        logger.info("資料庫初始化完成：%s", DB_PATH)
    finally:
        conn.close()


def upsert_course(course: Course) -> None:
    """
    插入或更新課程清單資料。
    使用先查詢再決定的方式保留現有的 notified 狀態，
    避免 INSERT OR REPLACE 重置已發送通知的標記。
    """
    conn = _get_connection()
    try:
        existing = conn.execute(
            "SELECT notified FROM courses WHERE course_no = ?",
            (course.course_no,),
        ).fetchone()

        # 保留已有的 notified 狀態
        notified = existing["notified"] if existing else 0

        conn.execute(
            """
            INSERT OR REPLACE INTO courses
                (course_no, class_date, class_name, credit_hours, district,
                 organizer, status, max_enroll, curr_enroll, eligibility,
                 notified, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))
            """,
            (
                course.course_no,
                course.class_date,
                course.class_name,
                course.credit_hours,
                course.district,
                course.organizer,
                course.status,
                course.max_enroll,
                course.curr_enroll,
                course.eligibility,
                notified,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def upsert_course_detail(detail: CourseDetail) -> None:
    """插入或更新課程明細資料"""
    conn = _get_connection()
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO course_details
                (course_no, organizer, class_date, class_hours, location,
                 contact_name, contact_phone, contact_email, reg_deadline,
                 max_enroll, eligibility, course_content, approval_status,
                 credit_hours, is_gov_training)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                detail.course_no,
                detail.organizer,
                detail.class_date,
                detail.class_hours,
                detail.location,
                detail.contact_name,
                detail.contact_phone,
                detail.contact_email,
                detail.reg_deadline,
                detail.max_enroll,
                detail.eligibility,
                detail.course_content,
                detail.approval_status,
                detail.credit_hours,
                detail.is_gov_training,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def get_existing_detail_ids() -> set[str]:
    """回傳已存在明細的課程編號集合，用於增量爬取判斷"""
    conn = _get_connection()
    try:
        rows = conn.execute("SELECT course_no FROM course_details").fetchall()
        return {row["course_no"] for row in rows}
    finally:
        conn.close()


def get_unnotified_courses() -> list[tuple[Course, CourseDetail | None]]:
    """
    查詢尚未發送通知的課程，LEFT JOIN 明細表。
    即使明細不存在也能發送基本的課程通知。
    """
    conn = _get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                c.course_no, c.class_date, c.class_name, c.credit_hours,
                c.district, c.organizer, c.status, c.max_enroll,
                c.curr_enroll, c.eligibility,
                d.organizer AS d_organizer, d.class_date AS d_class_date,
                d.class_hours, d.location, d.contact_name, d.contact_phone,
                d.contact_email, d.reg_deadline, d.max_enroll AS d_max_enroll,
                d.eligibility AS d_eligibility, d.course_content,
                d.approval_status, d.credit_hours AS d_credit_hours,
                d.is_gov_training
            FROM courses c
            LEFT JOIN course_details d ON c.course_no = d.course_no
            WHERE c.notified = 0
            ORDER BY c.class_date DESC
            """,
        ).fetchall()

        results: list[tuple[Course, CourseDetail | None]] = []
        for row in rows:
            course = Course(
                course_no=row["course_no"],
                class_date=row["class_date"],
                class_name=row["class_name"],
                credit_hours=row["credit_hours"],
                district=row["district"],
                organizer=row["organizer"],
                status=row["status"],
                max_enroll=row["max_enroll"],
                curr_enroll=row["curr_enroll"],
                eligibility=row["eligibility"],
            )

            detail = None
            if row["d_organizer"] is not None:
                detail = CourseDetail(
                    course_no=row["course_no"],
                    organizer=row["d_organizer"],
                    class_date=row["d_class_date"],
                    class_hours=row["class_hours"],
                    location=row["location"],
                    contact_name=row["contact_name"],
                    contact_phone=row["contact_phone"],
                    contact_email=row["contact_email"],
                    reg_deadline=row["reg_deadline"],
                    max_enroll=row["d_max_enroll"],
                    eligibility=row["d_eligibility"],
                    course_content=row["course_content"],
                    approval_status=row["approval_status"],
                    credit_hours=row["d_credit_hours"],
                    is_gov_training=row["is_gov_training"],
                )
            results.append((course, detail))

        return results
    finally:
        conn.close()


def mark_as_notified(course_no: str) -> None:
    """標記課程已發送 Telegram 通知"""
    conn = _get_connection()
    try:
        conn.execute(
            """
            UPDATE courses
            SET notified = 1, updated_at = datetime('now', 'localtime')
            WHERE course_no = ?
            """,
            (course_no,),
        )
        conn.commit()
        logger.info("已標記課程 %s 為已通知", course_no)
    finally:
        conn.close()


def list_courses() -> list[Course]:
    """查詢所有課程清單，依舉辦日期降序排列"""
    conn = _get_connection()
    try:
        rows = conn.execute(
            """
            SELECT course_no, class_date, class_name, credit_hours,
                   district, organizer, status, max_enroll, curr_enroll,
                   eligibility, notified
            FROM courses
            ORDER BY class_date DESC
            """,
        ).fetchall()

        return [
            Course(
                course_no=row["course_no"],
                class_date=row["class_date"],
                class_name=row["class_name"],
                credit_hours=row["credit_hours"],
                district=row["district"],
                organizer=row["organizer"],
                status=row["status"],
                max_enroll=row["max_enroll"],
                curr_enroll=row["curr_enroll"],
                eligibility=row["eligibility"],
            )
            for row in rows
        ]
    finally:
        conn.close()


def is_course_notified(course_no: str) -> bool:
    """查詢指定課程是否已發送通知"""
    conn = _get_connection()
    try:
        row = conn.execute(
            "SELECT notified FROM courses WHERE course_no = ?",
            (course_no,),
        ).fetchone()
        return bool(row and row["notified"])
    finally:
        conn.close()
