from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, model_validator, Field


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
    
    
class ApproveRejectSurveyRequest(BaseModel):
    survey_id: str = Field(..., min_length=1)
    action: Literal["approve", "reject"]
    approved_by: str = Field(..., min_length=1)
    approver_id: str = Field(..., min_length=1)

    reason: str | None = None
    reason_remark: str | None = None

    @model_validator(mode="after")
    def validate_rejection(self):
        if self.action == "reject":
            if not self.reason:
                raise ValueError("Reason is required when rejecting a survey.")

            if not self.reason_remark:
                raise ValueError(
                    "Reason remark is required when rejecting a survey."
                )

        return self
