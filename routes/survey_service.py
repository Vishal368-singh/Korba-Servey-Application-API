from typing import Any, Dict, List
from urllib import request
from fastapi import APIRouter, Body, Depends, Form, HTTPException, Request, status
from pathlib import Path
from sqlalchemy.inspection import inspect
from sqlalchemy.orm import Session
from auth import verify_token
from core.database import get_db
from schema.export_schema import SurveyExcelRequest
from schema.survey_track_status import ApproveRejectSurveyRequest
from services.survey_service import SurveyService
from utils.export_excel import generate_survey_land_building_excel
from utils.helper import multipart_to_survey_payload
import dotenv


dotenv.load_dotenv()
document_prefix = dotenv.get_key(dotenv.find_dotenv(), "document_prefix")
router = APIRouter()

# Save Survey Form Data into json (including GIS and other documents) to the database
@router.post("/survey-form")
def create_survey(
    request: Dict[str, Any],
    db: Session = Depends(get_db),
):
    return SurveyService(db).save_complete_survey(request)

# Save Survey Form Data (including GIS and other documents) to the database
@router.post("/survey-form-submit")
async def submit_survey_form(
    request: Request,
    db: Session = Depends(get_db),
):
    payload = await multipart_to_survey_payload(request)
    return SurveyService(db).submit_survey_form(payload)

# Get All Survey Data In Summary By Surveyor ID
@router.post("/all-survey-data-summary")
def get_all_survey_data_summary(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    surveyor_id = request.get("surveyor_id")
    return SurveyService(db).get_all_survey_data_summary(surveyor_id)


# Get Completed/Approved Survey Data Summary for a given Surveyor ID
@router.post("/completed-survey-data-summary")
def get_completed_survey_data(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    surveyor_id = request.get("surveyor_id")
    return SurveyService(db).get_approved_survey_data(surveyor_id)

# Get Pending or Rejected Survey Data Summary for a given Surveyor ID
@router.post("/pending-rejected-survey-data-summary")
def get_pending_rejected_survey_data(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    surveyor_id = request.get("surveyor_id")
    return SurveyService(db).get_pending_rejected_survey_data(surveyor_id)

# Get survey data for a given survey ID
@router.post("/survey-data-by-survey-id")
def get_survey_data_by_surveyor_id(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    survey_id = request.get("survey_id")
    return SurveyService(db).get_survey_data_by_survey_id(survey_id)

# Get Complete/approved survey data for a given Surveyor ID
@router.post("/completed-survey-data")
def get_completed_survey_data_by_surveyor_id(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    surveyor_id = request.get("surveyor_id")
    return SurveyService(db).get_approved_survey_data_by_surveyor_id(surveyor_id)

# Get Pending or Rejected survey data for a given Surveyor ID
@router.post("/pending-rejected-survey-data-detailed")
def get_pending_rejected_complete_survey_data_by_surveyor_id(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    surveyor_id = request.get("surveyor_id")
    return SurveyService(db).get_pending_rejected_complete_survey_data_by_surveyor_id(surveyor_id)


# All survey documents (including GIS and other documents) for all surveys in the database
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
        )


# Retrun a list of existing property IDs from the survey data
@router.post("/existing-property-id-list")
def get_existing_property_ids(
    db: Session = Depends(get_db),
):
    return SurveyService(db).get_existing_property_ids()


# Get survey data by existing property ID
@router.post("/survey-data-by-existing-property-id")
def get_survey_data_by_existing_property_id(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    existing_property_ids = request.get("existing_property_ids")

    if isinstance(existing_property_ids, str):
        existing_property_ids = [existing_property_ids]

    return SurveyService(db).get_survey_data_by_existing_property_id(
        existing_property_ids or []
    )
    
# To Check if the survey data exists for a given property ID/parcel no & property ids
@router.post("/check-survey-data-exists")
def check_survey_data_exists(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    property_id = request.get("property_id") or None
    parcel_no = request.get("parcel_no") or None
    existing_property_id = request.get("existing_property_id") or None
    # print(f"property_id: {property_id}, parcel_no: {parcel_no}, existing_property_id: {existing_property_id}")
    if not existing_property_id:
        return SurveyService(db).check_duplicate_property_id(parcel_no, property_id)
    else:
        return SurveyService(db).check_existing_property_id(existing_property_id)
    
    
# List of survey data for a given property ID/parcel no & property ids
@router.post("/existing-ids-survey-data-list")
def get_survey_data_list(
    db: Session = Depends(get_db),
):
   return SurveyService(db).get_existing_property_id_parcel_no_property_id()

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
        "download_url": f"{document_prefix}documents/reports/{output_file.name}"
    }


@router.post("/survey-approve-reject-by-surveyid")
def approve_reject_survey_by_survey_id(
    request: ApproveRejectSurveyRequest,
    db: Session = Depends(get_db),
):
    return SurveyService(db).approve_reject_survey(request)

@router.post("/survey-status-count")
def get_survey_status_count(
    db: Session = Depends(get_db),
):
    return SurveyService(db).get_survey_status_count()

    
# {
#   "updated_at_from": "2026-08-01",
#   "updated_at_to": "2026-08-04"
# }



# Developed APIs to retrieve Pending and Rejected survey summaries along with detailed survey information