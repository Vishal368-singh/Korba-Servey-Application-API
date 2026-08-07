from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from core.database import Base
from models.base import TimestampMixin


class SurveyTrackStatus(Base, TimestampMixin):
    __tablename__ = "survey_track_status"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)

    survey_id: Mapped[str] = mapped_column(String(100), nullable=True)
    surveyor_id: Mapped[str] = mapped_column(String(100), nullable=True)
    property_uid: Mapped[str] = mapped_column(String(100), nullable=True)

    approved_by: Mapped[str] = mapped_column(String(255), nullable=True)
    approver_id: Mapped[str] = mapped_column(String(100), nullable=True)

    survey_status: Mapped[str] = mapped_column(String(100), nullable=True)

    reason: Mapped[str] = mapped_column(String(255), nullable=True)
    reason_remark: Mapped[str] = mapped_column(Text, nullable=True)
    
    
    
# CREATE TABLE survey_track_status (
#     id SERIAL PRIMARY KEY,
#     survey_id VARCHAR(100) NULL,
#     surveyor_id VARCHAR(100) NULL,
#     property_uid VARCHAR(100) NULL,
#     approved_by VARCHAR(255) NULL,
#     approver_id VARCHAR(100) NULL,
#     survey_status VARCHAR(100) NULL,
#     reason VARCHAR(255) NULL,
#     reason_remark TEXT NULL,
#     created_at TIMESTAMP NULL,
#     updated_at TIMESTAMP NULL
# );
