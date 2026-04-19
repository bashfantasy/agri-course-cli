"""網頁爬蟲模組：抓取農藥管理人員訓練課程清單與明細"""

import logging
import re
import time

import httpx
from bs4 import BeautifulSoup

from agri_course.models import Course, CourseDetail

logger = logging.getLogger(__name__)

BASE_URL = "https://pesticide.aphia.gov.tw"

# 固定查詢參數：中部/雲林縣/已核准
LIST_PATH = "/information/Class/ClassList/"
LIST_PARAMS = {
    "CA_ClassDate_Start": "",
    "CA_ClassDate_End": "",
    "CA_ClassName": "",
    "CD_DistrictID": "2",
    "CD_CityCode": "13",
    "CA_CheckState": "3",
    "pagesize": "100",
}

DETAIL_PATH_TEMPLATE = "/information/Class/ClassContent/?CA_NO={course_no}"

# 請求超時秒數
REQUEST_TIMEOUT = 30
# 翻頁間隔秒數，避免對伺服器過度請求
PAGE_DELAY = 0.5


def fetch_course_list() -> list[Course]:
    """
    抓取所有課程清單。
    使用 pagesize=100 分頁，自動翻頁直到沒有更多資料。
    """
    courses: list[Course] = []
    page = 1

    with httpx.Client(timeout=REQUEST_TIMEOUT) as client:
        while True:
            params = {**LIST_PARAMS}
            if page == 1:
                params["newquery"] = "true"
            else:
                params["page"] = str(page)

            logger.info("正在抓取第 %d 頁課程清單...", page)
            response = client.get(
                f"{BASE_URL}{LIST_PATH}",
                params=params,
            )
            response.raise_for_status()

            page_courses = _parse_course_list(response.text)

            if not page_courses:
                logger.info("第 %d 頁無資料，停止翻頁", page)
                break

            courses.extend(page_courses)
            logger.info("第 %d 頁抓到 %d 筆課程", page, len(page_courses))

            page += 1
            time.sleep(PAGE_DELAY)

    logger.info("共抓取 %d 筆課程", len(courses))
    return courses


def _parse_course_list(html: str) -> list[Course]:
    """
    解析課程清單 HTML。
    每筆課程為 <tr class="select-this">，包含 11 個 <td>。
    """
    soup = BeautifulSoup(html, "html.parser")
    rows = soup.find_all("tr", class_="select-this")
    courses: list[Course] = []

    for row in rows:
        cells = row.find_all("td")
        if len(cells) < 11:
            logger.warning("資料行欄位數不足（%d），跳過", len(cells))
            continue

        # 從第一個 td 中的連結提取 CA_NO
        link = cells[0].find("a", href=True)
        if not link:
            logger.warning("找不到課程連結，跳過")
            continue

        match = re.search(r"CA_NO=(\d+)", link["href"])
        if not match:
            logger.warning("無法從連結提取 CA_NO：%s", link["href"])
            continue

        course_no = match.group(1)

        # NOTE: cells[1] 是空白欄位（可能用於線上報名按鈕），跳過
        try:
            course = Course(
                course_no=course_no,
                class_date=cells[2].get_text(strip=True),
                class_name=cells[3].get_text(strip=True),
                credit_hours=cells[4].get_text(strip=True),
                district=cells[5].get_text(strip=True),
                organizer=cells[6].get_text(strip=True),
                status=cells[7].get_text(strip=True),
                max_enroll=_parse_int(cells[8].get_text(strip=True)),
                curr_enroll=_parse_int(cells[9].get_text(strip=True)),
                eligibility=cells[10].get_text(strip=True),
            )
            courses.append(course)
        except (IndexError, ValueError) as e:
            logger.warning("解析課程 %s 失敗：%s", course_no, e)
            continue

    return courses


def fetch_course_detail(course_no: str) -> CourseDetail | None:
    """
    抓取單筆課程明細頁面並解析。
    明細頁是完整 HTML 頁面，欄位以 <th>/<td> 配對呈現。
    回傳 None 表示抓取或解析失敗。
    """
    url = f"{BASE_URL}{DETAIL_PATH_TEMPLATE.format(course_no=course_no)}"

    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT) as client:
            response = client.get(url)
            response.raise_for_status()
    except httpx.HTTPError as e:
        logger.error("抓取課程明細 %s 失敗：%s", course_no, e)
        return None

    return _parse_course_detail(course_no, response.text)


def _parse_course_detail(course_no: str, html: str) -> CourseDetail | None:
    """
    解析課程明細頁面 HTML。
    從 div.inner-table 中的 <th>/<td> 配對提取各欄位值。
    """
    soup = BeautifulSoup(html, "html.parser")

    # 建立欄位名稱到值的映射
    field_map: dict[str, str] = {}
    inner_table = soup.find("div", class_="inner-table")
    if not inner_table:
        logger.warning("課程 %s：找不到 inner-table", course_no)
        return None

    rows = inner_table.find_all("tr")  # type: ignore[union-attr]
    for row in rows:
        headers = row.find_all("th")
        values = row.find_all("td")

        for i, th in enumerate(headers):
            # 去掉欄位名稱中的冒號和空白
            field_name = th.get_text(strip=True).rstrip(":").rstrip(": ").strip()
            if not field_name:
                continue

            # 配對對應的 td 值
            if i < len(values):
                td = values[i]
                # 課程內容欄位保留換行（<BR> 標籤）
                if field_name == "課程內容":
                    # 將 <BR> 替換為換行符
                    for br in td.find_all("br"):
                        br.replace_with("\n")
                    field_map[field_name] = td.get_text(strip=False).strip()
                else:
                    field_map[field_name] = td.get_text(strip=True)

    try:
        detail = CourseDetail(
            course_no=course_no,
            organizer=field_map.get("辦理單位", ""),
            class_date=field_map.get("舉辦日期", ""),
            class_hours=field_map.get("上課時數", ""),
            location=field_map.get("上課地點", ""),
            contact_name=field_map.get("聯絡人姓名", ""),
            contact_phone=field_map.get("聯絡人電話", ""),
            contact_email=field_map.get("聯絡人E-mail", ""),
            reg_deadline=field_map.get("報名截止日期", ""),
            max_enroll=field_map.get("報名人數上限", ""),
            eligibility=field_map.get("報名資格條件限制", ""),
            course_content=field_map.get("課程內容", ""),
            approval_status=field_map.get("申請狀態", ""),
            credit_hours=field_map.get("認證時數", ""),
            is_gov_training=field_map.get("是否為主管機關辦理之在職訓練", ""),
        )
        return detail
    except Exception as e:
        logger.error("解析課程 %s 明細失敗：%s", course_no, e)
        return None


def _parse_int(text: str) -> int:
    """安全地將文字轉為整數，無法轉換時回傳 0"""
    try:
        return int(text)
    except (ValueError, TypeError):
        return 0
