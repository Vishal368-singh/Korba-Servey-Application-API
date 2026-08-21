from datetime import datetime

import dotenv
from fastapi import HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from models import (
    DocumentsCollected,
    GISInformation,
    LandBuildingArea,
    LandBuildingInformation,
    OwnerDetails,
    ParcelMaster,
    PropertyDetails,
    SmartAddressing,
    SurveyInformation,
    SurveyTrackStatus,
    SurveyorRemarks,
    TaxRelatedInformation,
    UserAuth,
    UtilityConnections,
    Verification,
)
from schema.survey_track_status import ApproveRejectSurveyRequest
from utils.generate_id import generate_unique_id
from utils.helper import (
    apply_model_defaults,
    extract_land_building_areas,
    find_existing_parcel_for_survey,
    first_item,
    multipart_to_survey_payload,
    repoint_property_uid,
    sanitize_for_model,
    to_dict,
    to_str_or_none,
    upsert_by_property_uid,
    upsert_document_record,
    upsert_land_building_area,
)
from utils.survey_constants import MODEL_MAPPING
from .upload_service import (
    DOCUMENT_FIELDS,
    save_base64_documents,
    save_single_base64_image,
    save_single_upload_image,
    save_upload_documents,
)


document_prefix = dotenv.get_key(".env", "document_prefix")


class SurveyService:
    RESPONSE_EXCLUDED_FIELDS = {
        "id",
        "property_uid",
        "created_at",
        "updated_at",
    }

    def __init__(self, db: Session):
        self.db = db

 
    # Save Complete Survey In json Format  
    def save_complete_survey(self, payload: dict, files_are_uploads: bool = False):
        try:
            payload = to_dict(payload)
            survey = to_dict(payload.get("survey_information"))
            payload["survey_information"] = survey
    
            parcel_no = to_str_or_none(survey.get("parcel_no"))
            property_id = to_str_or_none(survey.get("property_id"))
            existing_property_id = to_str_or_none(survey.get("existing_property_id"))
            
            if not parcel_no or not property_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Both parcel_no and property_id must be provided.",
                )

            property_uid = f"{parcel_no}{property_id}"
            survey["property_uid"] = property_uid

            existing_parcel = find_existing_parcel_for_survey(self, survey)
    
            is_resurvey = bool(existing_parcel)
            old_property_uid = existing_parcel.property_uid if existing_parcel else None
    
            if is_resurvey:
                # existing_property_id is frozen -- never overwritten once set.
                existing_property_id = existing_property_id or existing_parcel.existing_property_id
              
            else:
                # To check duplicate property_id for the same parcel_no
                duplicate_property_check = self.check_duplicate_property_id(parcel_no, property_id)
                if duplicate_property_check.get("exists"):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Property ID '{property_id}' already exists for the given parcel '{parcel_no}'.",
                    )
    
   
            survey["parcel_no"] = parcel_no
            survey["property_id"] = property_id
            survey["property_uid"] = property_uid
            survey["existing_property_id"] = existing_property_id
    
            # -----------------------------------
            # survey_id is ALWAYS regenerated 
            # -----------------------------------
            survey["survey_id"] = generate_unique_id(
                db=self.db,
                model=SurveyInformation,
                field_name="survey_id",
                size=8,
                prefix="SID"
            )

            surveyor_id = survey.get("surveyor_id")
            try:
                surveyor_id = int(surveyor_id) if surveyor_id is not None else None
            except (TypeError, ValueError):
                surveyor_id = None

            self.db.add(
                SurveyTrackStatus(
                    survey_id=survey["survey_id"],
                    surveyor_id=surveyor_id,
                    property_uid=property_uid,
                    survey_status="Pending",
                )
            )
    
            # -----------------------------------
            # Re-point every existing row from the OLD property_uid to the
            # NEW one BEFORE the section upsert loop runs, so those upserts
            # (which match on property_uid) update the same rows instead of
            # inserting duplicates.
            # -----------------------------------
            if is_resurvey and old_property_uid and old_property_uid != property_uid:
                target_parcel = (
                    self.db.query(ParcelMaster)
                    .filter(ParcelMaster.property_uid == property_uid)
                    .first()
                )
                if target_parcel:
                    existing_parcel.is_active = False
                else:
                    repoint_property_uid(self, old_property_uid, property_uid)
    
            # -----------------------------------
            # Save Documents
            # -----------------------------------
            documents_collected = to_dict(payload.get("documents_collected"))
            if files_are_uploads:
                saved_documents = save_upload_documents(
                    parcel_no=parcel_no,
                    property_id=property_id,
                    documents=documents_collected
                )
            else:
                saved_documents = save_base64_documents(
                    parcel_no=parcel_no,
                    property_id=property_id,
                    documents=documents_collected
                )
    
            # -----------------------------------
            # Save GIS Images
            # -----------------------------------
            gis_info = to_dict(payload.get("gis_information"))
    
            if gis_info:
                if files_are_uploads:
                    property_photo_path = save_single_upload_image(
                        parcel_no=parcel_no,
                        property_id=property_id,
                        category="gis",
                        file_name="property_photo",
                        upload=first_item(gis_info.get("property_photo_base64"))
                    )
                else:
                    property_photo_path = save_single_base64_image(
                        parcel_no=parcel_no,
                        property_id=property_id,
                        category="gis",
                        file_name="property_photo",
                        file_data=first_item(gis_info.get("property_photo_base64"))
                    )
                if property_photo_path:
                    gis_info["property_photo_path"] = property_photo_path
    
                if files_are_uploads:
                    front_elevation_photo_path = save_single_upload_image(
                        parcel_no=parcel_no,
                        property_id=property_id,
                        category="gis",
                        file_name="front_elevation_photo",
                        upload=first_item(gis_info.get("front_elevation_photo_base64"))
                    )
                else:
                    front_elevation_photo_path = save_single_base64_image(
                        parcel_no=parcel_no,
                        property_id=property_id,
                        category="gis",
                        file_name="front_elevation_photo",
                        file_data=first_item(gis_info.get("front_elevation_photo_base64"))
                    )
                if front_elevation_photo_path:
                    gis_info["front_elevation_photo_path"] = front_elevation_photo_path
    
                if files_are_uploads:
                    name_plate_photo_path = save_single_upload_image(
                        parcel_no=parcel_no,
                        property_id=property_id,
                        category="gis",
                        file_name="name_plate_photo",
                        upload=first_item(gis_info.get("name_plate_photo_base64"))
                    )
                else:
                    name_plate_photo_path = save_single_base64_image(
                        parcel_no=parcel_no,
                        property_id=property_id,
                        category="gis",
                        file_name="name_plate_photo",
                        file_data=first_item(gis_info.get("name_plate_photo_base64"))
                    )
                if name_plate_photo_path:
                    gis_info["name_plate_photo_path"] = name_plate_photo_path
    
                gis_info.pop("property_photo_base64", None)
                gis_info.pop("front_elevation_photo_base64", None)
                gis_info.pop("name_plate_photo_base64", None)
                gis_info.pop("property_photo", None)
    
            # -----------------------------------
            # Create / Update Parcel Master
            # -----------------------------------
            parcel = (
                self.db.query(ParcelMaster)
                .filter(ParcelMaster.property_uid == property_uid)
                .first()
            )
    
            if not parcel:
                parcel = ParcelMaster(
                    property_uid=property_uid,
                    parcel_no=parcel_no,
                    property_id=property_id,
                    existing_property_id=existing_property_id
                )
                self.db.add(parcel)
                self.db.flush()
            else:
                # All other values refresh on re-survey ...
                parcel.parcel_no = parcel_no
                parcel.property_id = property_id
                # ... except existing_property_id, which is frozen.
                parcel.existing_property_id = (
                    parcel.existing_property_id or existing_property_id
                )
    
            # -----------------------------------
            # Save all sections
            # -----------------------------------
            land_building_area_rows = []
    
            for section, model in MODEL_MAPPING.items():
    
                if section == "documents_collected":
                    continue
    
                section_data = to_dict(payload.get(section))
    
                if not section_data:
                    continue
    
                section_data = dict(section_data)
                section_data["property_uid"] = property_uid
    
                if model is SurveyInformation:
                    section_data["parcel_no"] = parcel_no
                    section_data["property_id"] = property_id
                    if str(section_data.get("property_location", "")).strip().lower() == "other":
                        section_data["property_location"] = section_data.get("property_location_other") or "Unknown"
                    else:
                        section_data["property_location"] = section_data.get("property_location") or "Unknown"
    
                else:
                    section_data.pop("parcel_no", None)
                    section_data.pop("property_id", None)
    
                if model is LandBuildingInformation:
                    land_building_area_rows = extract_land_building_areas(
                        self,
                        section_data=section_data,
                        property_uid=property_uid,
                        surveyor_id=survey.get("surveyor_id")
                    )
    
                section_data = sanitize_for_model(model, section_data)
                section_data = apply_model_defaults(model, section_data)
    
                # This now UPDATEs the re-pointed row (matched on the fresh
                # property_uid) if it exists, or INSERTs fresh if it doesn't --
                # i.e. every incoming field replaces the stored value.
                upsert_by_property_uid(self, model, section_data)
    
            for area_row in land_building_area_rows:
                upsert_land_building_area(self, area_row)
    
            # -----------------------------------
            # Save Document Records
            # -----------------------------------
            for doc in saved_documents:
                upsert_document_record(self, doc, property_uid)

            self._increment_surveyor_completed(survey.get("surveyor_id"))
    
            self.db.commit()
    
            return {
                "success": True,
                "message": "Survey submitted successfully.",
                "property_uid": property_uid,
                "survey_id": survey["survey_id"],
                "is_resurvey": is_resurvey
            }
    
        except SQLAlchemyError:
            self.db.rollback()
            raise
    
        except Exception:
            self.db.rollback()
            raise


    # Increment the completed survey count for the surveyor in the UserAuth table
    def _increment_surveyor_completed(self, surveyor_id: str | None):
        surveyor_id = to_str_or_none(surveyor_id)
        if not surveyor_id:
            return

        user = (
            self.db.query(UserAuth)
            .filter(UserAuth.surveyor_id == surveyor_id)
            .with_for_update()
            .first()
        )

        if not user:
            return

        try:
            completed_count = int(user.completed or 0)
        except (TypeError, ValueError):
            completed_count = 0

        user.completed = str(completed_count + 1)

    # Save Bulk Surveys In json Format
    def save_bulk_surveys(self, payloads):
        if not isinstance(payloads, list):
            payloads = [payloads]

        results = []
        success_count = 0
        failure_count = 0

        for index, payload in enumerate(payloads, start=1):
            try:
                result = self.save_complete_survey(payload)
                success_count += 1
                results.append({
                    "index": index,
                    "success": True,
                    "result": result,
                })
            except Exception as exc:
                failure_count += 1
                results.append({
                    "index": index,
                    "success": False,
                    "error": str(exc),
                })

        return {
            "success": True,
            "message": "Bulk survey sync completed.",
            "total": len(payloads),
            "saved": success_count,
            "failed": failure_count,
            "results": results,
        }


    # Save Data Comes From Multi Part Form Data
    def submit_survey_form(self, payload: dict):
        payload = to_dict(payload)

        if not to_dict(payload.get("survey_information")):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="survey_information is required.",
            )

        return self.save_complete_survey(payload, files_are_uploads=True)

    # Get approved survey data in summary by surveyor ID
    def get_approved_survey_data(
    self,
    surveyor_id: str,
    page: int = 1,
    limit: int = 10
    ):
        try:
            query = (
                self.db.query(
                    SurveyInformation.parcel_no,
                    SurveyInformation.property_uid,
                    SurveyInformation.survey_id,
                    SurveyInformation.surveyor_name,
                    SurveyInformation.surveyor_id,
                    SurveyInformation.zone,
                    SurveyInformation.survey_date,
                )
                .join(
                    SurveyTrackStatus,
                    SurveyInformation.survey_id == SurveyTrackStatus.survey_id,
                )
                .filter(
                    SurveyTrackStatus.survey_status == "Approved"
                )
            )

            if surveyor_id is not None:
                query = query.filter(
                    SurveyInformation.surveyor_id == surveyor_id
                )

            # Total records before pagination
            total_surveys = query.count()

            # Pagination
            offset = (page - 1) * limit

            survey_rows = (
                query
                .offset(offset)
                .limit(limit)
                .all()
            )

            surveys = {
                row.survey_id: {
                    "parcel_no": row.parcel_no,
                    "property_uid": row.property_uid,
                    "survey_id": row.survey_id,
                    "surveyor_name": row.surveyor_name,
                    "surveyor_id": row.surveyor_id,
                    "zone": row.zone,
                    "survey_date": row.survey_date,
                    "status": "Approved"
                }
                for row in survey_rows
            }

            total_pages = (
                (total_surveys + limit - 1) // limit
                if limit > 0 else 0
            )

            return {
                "success": True,
                "surveyor_id": surveyor_id,

                "pagination": {
                    "page": page,
                    "limit": limit,
                    "total_surveys": total_surveys,
                    "total_pages": total_pages,
                    "has_next": page < total_pages,
                    "has_previous": page > 1,
                },

                "surveys": surveys,
            }

        except Exception as e:
            self.db.rollback()
            raise e

    # Get Details of Survey Data By Survey ID
    def get_survey_data_by_survey_id(self, survey_id: str):
        try:
            survey_info = (
                self.db.query(SurveyInformation)
                .filter(SurveyInformation.survey_id == survey_id)
                .first()
            )

            if not survey_info:
                return {
                    "success": False,
                    "message": "Survey not found."
                }

            survey = {}

            for section, model in MODEL_MAPPING.items():
                if model is SurveyInformation:
                    data = survey_info
                elif hasattr(model, "property_uid"):
                    data = (
                        self.db.query(model)
                        .filter(model.property_uid == survey_info.property_uid)
                        .first()
                    )
                else:
                    data = None

                if data:
                    survey[section] = self._model_to_response_dict(data)

            land_building_areas = (
                self.db.query(LandBuildingArea)
                .filter(
                    LandBuildingArea.property_uid == survey_info.property_uid,
                    LandBuildingArea.area_type == "floor",
                )
                .order_by(
                    LandBuildingArea.level_no,
                )
                .all()
            )

            if land_building_areas:
                survey.setdefault("land_building_information", {})
                survey["land_building_information"]["floor_detail"] = (
                    self._build_floor_detail_response(land_building_areas)
                )

            documents = (
                self.db.query(DocumentsCollected)
                .filter(DocumentsCollected.property_uid == survey_info.property_uid)
                .all()
            )

            survey["documents_collected"] = (
                self._build_documents_collected_response(documents)
            )

            return {
                "success": True,
                "survey": survey
            }
        except Exception as e:
            self.db.rollback()
            raise e

    # Get pending or rejected survey data in summary by surveyor ID
    def get_pending_rejected_survey_data(
    self,
    surveyor_id: str,
    pending_page: int = 1,
    rejected_page: int = 1,
    limit: int = 10
    ):
        try:
            # Base query
            query = (
                self.db.query(
                    SurveyInformation.parcel_no,
                    SurveyInformation.property_uid,
                    SurveyInformation.survey_id,
                    SurveyInformation.surveyor_name,
                    SurveyInformation.surveyor_id,
                    SurveyInformation.zone,
                    SurveyInformation.survey_date,
                    SurveyTrackStatus.survey_status,
                )
                .join(
                    SurveyTrackStatus,
                    SurveyInformation.survey_id == SurveyTrackStatus.survey_id,
                )
                .filter(
                    SurveyTrackStatus.survey_status.in_(
                        ["Pending", "Rejected"]
                    )
                )
            )

            if surveyor_id:
                query = query.filter(
                    SurveyInformation.surveyor_id == surveyor_id
                )

            # Separate queries
            pending_query = query.filter(
                SurveyTrackStatus.survey_status == "Pending"
            )

            rejected_query = query.filter(
                SurveyTrackStatus.survey_status == "Rejected"
            )

            # Total counts
            total_pending = pending_query.count()
            total_rejected = rejected_query.count()

            # -----------------------------
            # Pending Pagination
            # -----------------------------
            pending_offset = (pending_page - 1) * limit

            pending_rows = (
                pending_query
                .offset(pending_offset)
                .limit(limit)
                .all()
            )

            # -----------------------------
            # Rejected Pagination
            # -----------------------------
            rejected_offset = (rejected_page - 1) * limit

            rejected_rows = (
                rejected_query
                .offset(rejected_offset)
                .limit(limit)
                .all()
            )

            # -----------------------------
            # Build Pending
            # -----------------------------
            pending_surveys = {}

            for row in pending_rows:

                pending_surveys[row.survey_id] = {
                    "parcel_no": row.parcel_no,
                    "property_uid": row.property_uid,
                    "survey_id": row.survey_id,
                    "surveyor_name": row.surveyor_name,
                    "surveyor_id": row.surveyor_id,
                    "zone": row.zone,
                    "survey_date": row.survey_date,
                    "status": row.survey_status,
                }

            # -----------------------------
            # Build Rejected
            # -----------------------------
            rejected_surveys = {}

            for row in rejected_rows:

                rejected_surveys[row.survey_id] = {
                    "parcel_no": row.parcel_no,
                    "property_uid": row.property_uid,
                    "survey_id": row.survey_id,
                    "surveyor_name": row.surveyor_name,
                    "surveyor_id": row.surveyor_id,
                    "zone": row.zone,
                    "survey_date": row.survey_date,
                    "status": row.survey_status,
                }

            # -----------------------------
            # Total Pages
            # -----------------------------
            pending_total_pages = (
                (total_pending + limit - 1) // limit
                if limit > 0 else 0
            )

            rejected_total_pages = (
                (total_rejected + limit - 1) // limit
                if limit > 0 else 0
            )

            # -----------------------------
            # Response
            # -----------------------------
            return {
                "success": True,
                "surveyor_id": surveyor_id,

                "pending": {
                    "total_surveys": total_pending,
                    "page": pending_page,
                    "limit": limit,
                    "total_pages": pending_total_pages,
                    "has_next": pending_page < pending_total_pages,
                    "has_previous": pending_page > 1,
                    "surveys": pending_surveys,
                },

                "rejected": {
                    "total_surveys": total_rejected,
                    "page": rejected_page,
                    "limit": limit,
                    "total_pages": rejected_total_pages,
                    "has_next": rejected_page < rejected_total_pages,
                    "has_previous": rejected_page > 1,
                    "surveys": rejected_surveys,
                },
            }

        except Exception as e:
            self.db.rollback()
            raise e
    
    
     # Get pending/rejected survey data in detail by surveyor ID
   
   
    def get_pending_rejected_complete_survey_data_by_surveyor_id(
        self,
        surveyor_id: str,
        pending_page: int = 1,
        rejected_page: int = 1,
        limit: int = 10
    ):
        try:

            # ---------------------------------------------------------
            # Base Query
            # ---------------------------------------------------------
            base_query = (
                self.db.query(
                    SurveyInformation,
                    SurveyTrackStatus.survey_status
                )
                .join(
                    SurveyTrackStatus,
                    SurveyInformation.survey_id == SurveyTrackStatus.survey_id
                )
                .filter(
                    SurveyTrackStatus.survey_status.in_(
                        ["Pending", "Rejected"]
                    )
                )
            )

            if surveyor_id is not None:
                base_query = base_query.filter(
                    SurveyInformation.surveyor_id == surveyor_id
                )

            # ---------------------------------------------------------
            # Separate Pending & Rejected Queries
            # ---------------------------------------------------------
            pending_query = base_query.filter(
                SurveyTrackStatus.survey_status == "Pending"
            )

            rejected_query = base_query.filter(
                SurveyTrackStatus.survey_status == "Rejected"
            )

            # ---------------------------------------------------------
            # Total Counts
            # ---------------------------------------------------------
            total_pending = pending_query.count()
            total_rejected = rejected_query.count()

            # ---------------------------------------------------------
            # Pending Pagination
            # ---------------------------------------------------------
            pending_offset = (pending_page - 1) * limit

            pending_rows = (
                pending_query
                .offset(pending_offset)
                .limit(limit)
                .all()
            )

            # ---------------------------------------------------------
            # Rejected Pagination
            # ---------------------------------------------------------
            rejected_offset = (rejected_page - 1) * limit

            rejected_rows = (
                rejected_query
                .offset(rejected_offset)
                .limit(limit)
                .all()
            )

            pending_surveys = {}
            rejected_surveys = {}

            # ---------------------------------------------------------
            # Process Pending + Rejected
            # ---------------------------------------------------------
            for survey_info, survey_status in pending_rows + rejected_rows:

                property_uid = survey_info.property_uid

                survey_data = {}

                for section, model in MODEL_MAPPING.items():

                    if model is SurveyInformation:
                        data = survey_info

                    elif hasattr(model, "property_uid"):
                        data = (
                            self.db.query(model)
                            .filter(
                                model.property_uid == property_uid
                            )
                            .first()
                        )

                    else:
                        data = None

                    if data:
                        survey_data[section] = (
                            self._model_to_response_dict(data)
                        )

                # -----------------------------------------------------
                # Land & Building Information
                # -----------------------------------------------------
                land_building_areas = (
                    self.db.query(LandBuildingArea)
                    .filter(
                        LandBuildingArea.property_uid == property_uid,
                        LandBuildingArea.area_type == "floor",
                    )
                    .order_by(
                        LandBuildingArea.level_no
                    )
                    .all()
                )

                if land_building_areas:

                    survey_data.setdefault(
                        "land_building_information",
                        {}
                    )

                    survey_data[
                        "land_building_information"
                    ]["floor_detail"] = (
                        self._build_floor_detail_response(
                            land_building_areas
                        )
                    )

                # -----------------------------------------------------
                # Documents
                # -----------------------------------------------------
                documents = (
                    self.db.query(DocumentsCollected)
                    .filter(
                        DocumentsCollected.property_uid == property_uid
                    )
                    .all()
                )

                survey_data["documents_collected"] = (
                    self._build_documents_collected_response(
                        documents
                    )
                )

                # -----------------------------------------------------
                # Store According To Status
                # -----------------------------------------------------
                if survey_status == "Pending":

                    pending_surveys[
                        survey_info.survey_id
                    ] = survey_data

                elif survey_status == "Rejected":

                    rejected_surveys[
                        survey_info.survey_id
                    ] = survey_data

            # ---------------------------------------------------------
            # Page Calculations
            # ---------------------------------------------------------
            pending_total_pages = (
                (total_pending + limit - 1) // limit
                if limit > 0 else 0
            )

            rejected_total_pages = (
                (total_rejected + limit - 1) // limit
                if limit > 0 else 0
            )

            if pending_total_pages > 0:
                pending_page = min(pending_page, pending_total_pages)
            else:
                pending_page = 1

            if rejected_total_pages > 0:
                rejected_page = min(rejected_page, rejected_total_pages)
            else:
                rejected_page = 1

            # ---------------------------------------------------------
            # Final Response
            # ---------------------------------------------------------
            return {

                "success": True,

                "surveyor_id": surveyor_id,

                "pending": {

                    "total_surveys": total_pending,

                    "page": pending_page,

                    "limit": limit,

                    "total_pages": pending_total_pages,

                    "has_next": pending_page < pending_total_pages,

                    "has_previous": pending_page > 1,

                    "surveys": pending_surveys,
                },

                "rejected": {

                    "total_surveys": total_rejected,

                    "page": rejected_page,

                    "limit": limit,

                    "total_pages": rejected_total_pages,

                    "has_next": rejected_page < rejected_total_pages,

                    "has_previous": rejected_page > 1,

                    "surveys": rejected_surveys,
                },
            }

        except Exception as e:

            self.db.rollback()
            raise e
    
    # Get all survey data in summary
    def get_all_survey_data_summary(
    self,
    surveyor_id: str,
    page: int = 1,
    limit: int = 10
        ):
        try:

            query = (
                self.db.query(
                    SurveyInformation.parcel_no,
                    SurveyInformation.property_uid,
                    SurveyInformation.survey_id,
                    SurveyInformation.surveyor_name,
                    SurveyInformation.surveyor_id,
                    SurveyInformation.zone,
                    SurveyInformation.survey_date,
                    SurveyTrackStatus.survey_status
                )
                .join(
                    SurveyTrackStatus,
                    SurveyInformation.survey_id == SurveyTrackStatus.survey_id
                )
            )

            if surveyor_id is not None:
                query = query.filter(
                    SurveyInformation.surveyor_id == surveyor_id
                )

            # Total records before pagination
            total_surveys = query.count()

            # Pagination
            offset = (page - 1) * limit

            survey_rows = (
                query
                .offset(offset)
                .limit(limit)
                .all()
            )

            surveys = {
                row.survey_id: {
                    "parcel_no": row.parcel_no,
                    "property_uid": row.property_uid,
                    "survey_id": row.survey_id,
                    "surveyor_name": row.surveyor_name,
                    "surveyor_id": row.surveyor_id,
                    "zone": row.zone,
                    "survey_date": row.survey_date,
                    "status": row.survey_status
                }
                for row in survey_rows
            }

            total_pages = (
                (total_surveys + limit - 1) // limit
                if limit > 0 else 0
            )

            return {
                "success": True,
                "surveyor_id": surveyor_id,
                "total_surveys": total_surveys,
                "page": page,
                "limit": limit,
                "total_pages": total_pages,
                "has_next": page < total_pages,
                "has_previous": page > 1,
                "surveys": surveys,
            }

        except Exception as e:
            self.db.rollback()
            raise e
        
        
    # Get Approved Survey Data In detailed By Surveyor ID
    def get_approved_survey_data_by_surveyor_id(
        self,
        surveyor_id: str,
        page: int = 1,
        limit: int = 20
        ):
        try:
            query = (
                self.db.query(SurveyInformation)
                .join(
                    SurveyTrackStatus,
                    SurveyInformation.survey_id == SurveyTrackStatus.survey_id
                )
                .filter(
                    SurveyTrackStatus.survey_status == "Approved"
                )
            )

            if surveyor_id is not None:
                query = query.filter(
                    SurveyInformation.surveyor_id == surveyor_id
                )

            # Total records before pagination
            total_surveys = query.count()

            # Total pages
            total_pages = (
                (total_surveys + limit - 1) // limit
                if limit > 0 else 0
            )
                
            # If requested page is greater than total pages
            if page > total_pages:
                return {
                    "success": True,
                    "surveyor_id": surveyor_id,
                    "pagination": {
                        "page": page,
                        "limit": limit,
                        "total_surveys": "",
                        "total_pages": total_pages,
                        "has_next": False,
                        "has_previous": page > 1 and total_pages > 0,
                    },
                    "message": "Requested page exceeds total pages.",
                    "surveys": {}
                }
            
            # Prevent invalid page
            if total_pages > 0:
                page = min(page, total_pages)
            else:
                page = 1

            # Pagination
            offset = (page - 1) * limit

            survey_rows = (
                query
                .offset(offset)
                .limit(limit)
                .all()
            )

            surveys = {}

            for row in survey_rows:

                property_uid = row.property_uid

                survey_data = {}

                # -----------------------------------
                # Survey related models
                # -----------------------------------
                for section, model in MODEL_MAPPING.items():

                    if model is SurveyInformation:
                        data = row

                    elif hasattr(model, "property_uid"):
                        data = (
                            self.db.query(model)
                            .filter(
                                model.property_uid == property_uid
                            )
                            .first()
                        )

                    else:
                        data = None

                    if data:
                        survey_data[section] = (
                            self._model_to_response_dict(data)
                        )

                # -----------------------------------
                # Land Building Areas
                # -----------------------------------
                land_building_areas = (
                    self.db.query(LandBuildingArea)
                    .filter(
                        LandBuildingArea.property_uid == property_uid,
                        LandBuildingArea.area_type == "floor",
                    )
                    .order_by(
                        LandBuildingArea.level_no
                    )
                    .all()
                )

                if land_building_areas:

                    survey_data.setdefault(
                        "land_building_information",
                        {}
                    )

                    survey_data[
                        "land_building_information"
                    ]["floor_detail"] = (
                        self._build_floor_detail_response(
                            land_building_areas
                        )
                    )

                # -----------------------------------
                # Documents
                # -----------------------------------
                documents = (
                    self.db.query(DocumentsCollected)
                    .filter(
                        DocumentsCollected.property_uid == property_uid
                    )
                    .all()
                )

                survey_data["documents_collected"] = (
                    self._build_documents_collected_response(
                        documents
                    )
                )

                surveys[row.survey_id] = survey_data

            return {
                "success": True,
                "surveyor_id": surveyor_id,

                "pagination": {
                    "page": page,
                    "limit": limit,
                    "total_surveys": total_surveys,
                    "total_pages": total_pages,
                    "has_next": page < total_pages,
                    "has_previous": page > 1,
                },

                "surveys": surveys,
            }

        except Exception as e:
            self.db.rollback()
            raise e
        
        
    # Helper functions to build response dictionaries for each section
    def _model_to_response_dict(self, data):
        response = {
            column.name: getattr(data, column.name)
            for column in data.__table__.columns
            if column.name not in self.RESPONSE_EXCLUDED_FIELDS
            and getattr(data, column.name) is not None
        }

        if isinstance(data, GISInformation):
            for path_field in (
                "property_photo_path",
                "front_elevation_photo_path",
                "name_plate_photo_path",
            ):
                if path_field in response:
                    response[path_field] = self._prefix_document_path(
                        response[path_field]
                    )

        return response

    # Prefix document path with the base URL
    def _prefix_document_path(self, path: str | None):
        if not path:
            return path

        path = str(path)
        if path.startswith(("http://", "https://")):
            return path

        return f"{document_prefix or ''}{path}"

    # Build the floor detail response
    def _build_floor_detail_response(self, land_building_areas):
        return [
            {
                "floor": area.level_name,
                "area": area.area,
                "usage_factor": area.usage_factor,
                "usage_type": area.usage_type,
                "construction_type": area.construction_type,
                "roof_type": area.roof_type,
                "tenant_name": area.tenant_name,
                "tenant_mobile": area.tenant_mobile_number,
                "tenant_since": area.tenant_since,
                "shops_count": area.number_of_shops,
            }
            for area in land_building_areas
        ]

    # Build documents-collected response
    def _build_documents_collected_response(self, documents):
        documents_by_type = {field: [] for field in DOCUMENT_FIELDS}
        for document in documents:
            if document.document_type in documents_by_type and document.file_path:
                documents_by_type[document.document_type].append(document.file_path)

        response = {}
        for field, file_paths in documents_by_type.items():
            response[field] = "Yes" if file_paths else None
            response[f"{field}_files"] = [
                self._prefix_document_path(path)
                for path in file_paths
            ]
        return response

    # Get all survey documents across all surveys in the database
    def get_all_survey_documents(self):
        try:
            documents = self.db.query(DocumentsCollected).all()
            return documents
        except Exception as e:
            self.db.rollback()
            raise e

    # Get the list of existing property IDs
    def get_existing_property_ids(self):
        try:
            results = (
                self.db.query(
                    ParcelMaster.existing_property_id,
                    OwnerDetails.owner_name,
                    OwnerDetails.mobile_number,
                    OwnerDetails.father_husband_name,
                )
                .join(
                    OwnerDetails,
                    ParcelMaster.property_uid == OwnerDetails.property_uid,
                )
                .filter(
                ParcelMaster.is_active.is_(True),
                ParcelMaster.existing_property_id.is_not(None),
                ParcelMaster.existing_property_id != ""
            )
                .all()
            )
            

            return [
                {
                    "existing_property_id": row.existing_property_id,
                    "owner_name": row.owner_name,
                    "mobile_number": row.mobile_number,
                    "father_husband_name": row.father_husband_name,
                }
                for row in results
            ]

        except Exception:
            self.db.rollback()
            raise
        
    # Get all table data corresponding to the existing property IDs
    def get_survey_data_by_existing_property_id(self, property_ids):
        try:
            if not property_ids:
                return {}

            all_data = {}
          
            property_uids = (
                self.db.query(ParcelMaster.property_uid)
                .filter(
                    or_(
                        ParcelMaster.property_id.in_(property_ids),
                        ParcelMaster.existing_property_id.in_(property_ids),
                        ParcelMaster.parcel_no.in_(property_ids),
                    )
                )
                .all()
            )
            property_uids = [pu[0] for pu in property_uids]
            
            
            for section, model in MODEL_MAPPING.items():
                if hasattr(model, "property_uid"):
                    row = (
                        self.db.query(model)
                        .filter(model.property_uid.in_(property_uids))
                        .first()
                    )

                    all_data[section] = (
                        {column.name: getattr(row, column.name) for column in row.__table__.columns}
                        if row
                        else {}
                    )
            return all_data
        
        except Exception as e:
            self.db.rollback()
            raise e
    

    # Check whether an existing property ID already exists
    def check_existing_property_id(self, existing_property_id: str):
        try:
            existing_property = (
                self.db.query(ParcelMaster)
                .filter(ParcelMaster.existing_property_id == existing_property_id)
                .first()
            )
            if existing_property:
                return {
                    "exists": True,
                    "message": "Existing property ID already exists.",
                    "property_uid": existing_property.property_uid,
                    "parcel_no": existing_property.parcel_no,
                    "property_id": existing_property.property_id,
                }
            else:
                return {"exists": False}
        except Exception as e:
            self.db.rollback()
            raise e
        
    # Check whether a parcel contains a duplicate property ID
    def check_duplicate_property_id(self, parcel_no: str, property_id: str):
        try:
            existing_property = (
                self.db.query(ParcelMaster)
                .filter(
                    ParcelMaster.parcel_no == parcel_no,
                    ParcelMaster.property_id == property_id
                )
                .first()
            )

            # query = (
            #     self.db.query(ParcelMaster)
            #     .filter(
            #         ParcelMaster.parcel_no == parcel_no,
            #         ParcelMaster.property_id == property_id
            #     )
            # )

            # print(query.statement.compile(compile_kwargs={"literal_binds": True}))
            # print(query.first())
            # print(f"existing_property: {existing_property}")
            if existing_property:
                return {
                    "exists": True,
                    "message": "Property ID exists for the given parcel.",
                    "property_uid": existing_property.property_uid,
                    "parcel_no": existing_property.parcel_no,
                    "property_id": existing_property.property_id,
                }
            else:
                return {"exists": False}
        except Exception as e:
            self.db.rollback()
            raise e
    
    
    # Return a list of existing property IDs, parcel numbers, and property IDs
    def get_existing_property_id_parcel_no_property_id(self):
        try:
            results = (
                self.db.query(
                    ParcelMaster.existing_property_id,
                    ParcelMaster.parcel_no,
                    ParcelMaster.property_id,
                )
                .filter(
                    ParcelMaster.is_active.is_(True),
                    ParcelMaster.existing_property_id.is_not(None),
                    ParcelMaster.existing_property_id != ""
                )
                .all()
            )
            existing_property_id = [row.existing_property_id for row in results]
            parcel_no = [row.parcel_no for row in results]
            property_id = [row.property_id for row in results]

            return {
                "existing_property_id": existing_property_id,
                "parcel_no": parcel_no,
                "property_id": property_id,
            }

        except Exception:
            self.db.rollback()
            raise



    # Approve & reject survey by survey ID
    def approve_reject_survey(
    self,
    request: ApproveRejectSurveyRequest
):
        try:
            survey_status = (
                self.db.query(SurveyTrackStatus)
                .filter(
                    SurveyTrackStatus.survey_id == request.survey_id
                )
                .first()
            )

            if not survey_status:
                raise HTTPException(
                    status_code=404,
                    detail="Survey not found."
                )

            # Approve
            if request.action == "approve":

                survey_status.survey_status = "Approved"
                survey_status.approved_by = request.approved_by
                survey_status.approver_id = request.approver_id
                survey_status.reason = None
                survey_status.reason_remark = None

            # Reject
            else:

                survey_status.survey_status = "Rejected"
                survey_status.approved_by = request.approved_by
                survey_status.approver_id = request.approver_id
                survey_status.reason = request.reason
                survey_status.reason_remark = request.reason_remark
            
            survey_status.updated_at = datetime.utcnow()

            self.db.commit()
            self.db.refresh(survey_status)

            return {
                "survey_id": survey_status.survey_id,
                "status": survey_status.survey_status
            }

        except HTTPException:
            self.db.rollback()
            raise

        except SQLAlchemyError:
            self.db.rollback()
            raise
        
    # Get the count of approved, pending, and rejected surveys
    def get_survey_status_count(self):
        try:
            query = (
                self.db.query(
                    SurveyTrackStatus.survey_status,
                    func.count(SurveyTrackStatus.survey_status).label("count")
                )
                .join(
                    SurveyInformation,
                    SurveyTrackStatus.survey_id == SurveyInformation.survey_id
                )
                .group_by(SurveyTrackStatus.survey_status)
            )

            results = query.all()

            status_counts = {
                "Total": 0,
                "Approved": 0,
                "Pending": 0,
                "Rejected": 0
            }

            for status, count in results:
                if status in status_counts:
                    status_counts[status] = count

            status_counts["Total"] = sum(status_counts.values())

            return {
                "status_counts": status_counts
            }

        except Exception as e:
            self.db.rollback()
            raise e