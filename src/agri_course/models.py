"""課程資料模型定義"""

from dataclasses import dataclass


@dataclass
class Course:
    """
    課程清單資料模型，對應清單頁表格中的一行資料。
    course_no 即為網站的 CA_NO，作為唯一識別碼。
    """

    course_no: str
    class_date: str
    class_name: str
    credit_hours: str
    district: str
    organizer: str
    status: str
    max_enroll: int
    curr_enroll: int
    eligibility: str


@dataclass
class CourseDetail:
    """
    課程明細資料模型，對應明細頁面的所有欄位。
    包含聯絡人資訊、上課地點等清單頁不包含的詳細資料。
    """

    course_no: str
    organizer: str
    class_date: str
    class_hours: str
    location: str
    contact_name: str
    contact_phone: str
    contact_email: str
    reg_deadline: str
    max_enroll: str
    eligibility: str
    course_content: str
    approval_status: str
    credit_hours: str
    is_gov_training: str
