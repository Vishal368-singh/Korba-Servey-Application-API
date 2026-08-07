from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class SurveyTrackStatusBase(BaseModel):
    survey_id: Optional[str] = None
    surveyor_id: Optional[str] = None
    property_uid: Optional[str] = None

    approved_by: Optional[str] = None
    approver_id: Optional[str] = None

    survey_status: Optional[str] = None

    reason: Optional[str] = None
    reason_remark: Optional[str] = None


class SurveyTrackStatusCreate(SurveyTrackStatusBase):
    pass


class SurveyTrackStatusUpdate(SurveyTrackStatusBase):
    pass


class SurveyTrackStatusResponse(SurveyTrackStatusBase):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
