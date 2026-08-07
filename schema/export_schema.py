from typing import Optional
from pydantic import BaseModel

class SurveyExcelRequest(BaseModel):
    updated_at_from: Optional[str] = None
    updated_at_to: Optional[str] = None