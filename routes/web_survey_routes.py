from pathlib import Path
from typing import Any, Dict

import dotenv
from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from core.database import get_db
from routes.apk_survey_routes import _get_surveyor_id
from schema.export_schema import SurveyExcelRequest
from schema.survey_track_status import ApproveRejectSurveyRequest
from services.survey_service import SurveyService
from utils.export_excel import generate_survey_land_building_excel
from utils.helper import multipart_to_survey_payload


dotenv.load_dotenv()
document_prefix = dotenv.get_key(dotenv.find_dotenv(), "document_prefix")
router = APIRouter()

# Get All Survey Data In Summary By Surveyor ID For Web Portal
@router.post("/all-survey-data-summary")
def get_all_survey_data_summary(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    surveyor_id = _get_surveyor_id(request)
    page = request.get("page", 1)
    limit = 20
    return SurveyService(db).get_all_survey_data_summary(
        surveyor_id=surveyor_id,
        page=page,
        limit=limit
    )


# Get Completed/Approved Survey Data Summary for a given Surveyor ID For Web Portal
@router.post("/completed-survey-data-summary")
def get_completed_survey_data(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    surveyor_id = _get_surveyor_id(request)
    page = request.get("page", 1)
    limit = 20
    return SurveyService(db).get_approved_survey_data(surveyor_id, page, limit)


# Get Pending or Rejected Survey Data Summary for a given Surveyor ID For Web Portal
@router.post("/pending-rejected-survey-data-summary")
def get_pending_rejected_survey_data(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    surveyor_id = _get_surveyor_id(request)
    page = request.get("page", 1)
    limit = 20
    return SurveyService(db).get_pending_rejected_survey_data(surveyor_id, page, limit)


# Get Pending or Rejected survey data for a given Surveyor ID For Web Portal
@router.post("/pending-rejected-survey-data-detailed")
def get_pending_rejected_complete_survey_data_by_surveyor_id(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    surveyor_id = _get_surveyor_id(request)
    page = request.get("page", 1)
    limit = 20
    return SurveyService(db).get_pending_rejected_complete_survey_data_by_surveyor_id(surveyor_id, page, limit)

# Get survey data for a given survey ID For Web Portal
@router.post("/survey-data-by-survey-id")
def get_survey_data_by_surveyor_id(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    survey_id = request.get("survey_id")
    return SurveyService(db).get_survey_data_by_survey_id(survey_id)




# All survey documents (including GIS and other documents) for all surveys in the database For Web Portal
@router.post("/all-survey-documents")
async def get_all_data(
    db: Session = Depends(get_db),
):
    try:
        return SurveyService(db).get_all_survey_documents()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc




# Approve or Reject survey data for a given survey ID Through Web Portal
@router.post("/survey-approve-reject-by-surveyid")
def approve_reject_survey_by_survey_id(
    request: ApproveRejectSurveyRequest,
    db: Session = Depends(get_db),
):
    return SurveyService(db).approve_reject_survey(request)


# Get Count of survey data based on their status (completed, pending, rejected) For Web Portal
@router.post("/survey-status-count")
def get_survey_status_count(
    db: Session = Depends(get_db),
):
    return SurveyService(db).get_survey_status_count()

# Generate Excel file for survey data for a given surveyor ID
@router.post("/generate-survey-excel")
def generate_survey_excel(
    request: SurveyExcelRequest,
    db: Session = Depends(get_db),
):
    output_dir = Path("documents/reports")
    output_dir.mkdir(parents=True, exist_ok=True)

    output_file = output_dir / "Complete_Property_Details.xlsx"

    # Delete previous report if it exists
    if output_file.exists():
        output_file.unlink()

    generate_survey_land_building_excel(
        db=db,
        output_path=str(output_file),
        updated_at_from=request.updated_at_from,
        updated_at_to=request.updated_at_to,
    )

    return {
        "message": "Excel generated successfully.",
        "file_name": output_file.name,
        "file_path": str(output_file),
        "download_url": f"{document_prefix}documents/reports/{output_file.name}",
    }

