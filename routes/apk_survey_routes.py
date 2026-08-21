from pathlib import Path
from typing import Any, Dict

import dotenv
from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from core.database import get_db
from schema.export_schema import SurveyExcelRequest
from schema.survey_track_status import ApproveRejectSurveyRequest
from services.survey_service import SurveyService
from utils.export_excel import generate_survey_land_building_excel
from utils.helper import multipart_to_survey_payload


dotenv.load_dotenv()
document_prefix = dotenv.get_key(dotenv.find_dotenv(), "document_prefix")
router = APIRouter()



################## Mobile App APIs ##################

def _get_surveyor_id(payload: Dict[str, Any]) -> Any:
    return payload.get("surveyor_id")


def _normalize_existing_property_ids(payload: Dict[str, Any]) -> list:
    existing_property_ids = payload.get("existing_property_ids")
    if isinstance(existing_property_ids, str):
        return [existing_property_ids]
    return existing_property_ids or []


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


# Get Complete/approved survey data for a given Surveyor ID for mobile app synchronization
@router.post("/completed-survey-data")
def get_completed_survey_data_by_surveyor_id(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    surveyor_id = _get_surveyor_id(request)
    page = request.get("page", 1)
    limit = 20
    return SurveyService(db).get_approved_survey_data_by_surveyor_id(surveyor_id, page, limit)


# Return a list of existing property IDs from the survey data For Mobile App 
@router.post("/existing-property-id-list")
def get_existing_property_ids(
    db: Session = Depends(get_db),
):
    return SurveyService(db).get_existing_property_ids()


# Get survey data by existing property ID For Mobile App
@router.post("/survey-data-by-existing-property-id")
def get_survey_data_by_existing_property_id(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    return SurveyService(db).get_survey_data_by_existing_property_id(
        _normalize_existing_property_ids(request)
    )



# To check if the survey data exists for a given property ID/parcel no & property ids For Mobile App
@router.post("/check-survey-data-exists")
def check_survey_data_exists(
    request: dict = Body(...),
    db: Session = Depends(get_db),
):
    property_id = request.get("property_id") or None
    parcel_no = request.get("parcel_no") or None
    existing_property_id = request.get("existing_property_id") or None

    if not existing_property_id:
        return SurveyService(db).check_duplicate_property_id(parcel_no, property_id)
    return SurveyService(db).check_existing_property_id(existing_property_id)


# List of survey data for a given property ID/parcel no & property ids For Mobile App
@router.post("/existing-ids-survey-data-list")
def get_survey_data_list(
    db: Session = Depends(get_db),
):
    return SurveyService(db).get_existing_property_id_parcel_no_property_id()


