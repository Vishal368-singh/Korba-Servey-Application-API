from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time
from decimal import Decimal
from pathlib import Path
from typing import Any

from dotenv import get_key, load_dotenv
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import func
from sqlalchemy.orm import Session

from models.documents_collected import DocumentsCollected
from models.gis_information import GISInformation
from models.land_building_information import LandBuildingInformation
from models.land_building_area import LandBuildingArea
# from models.occupier_details import OccupierDetails
# from models.owner_declaration import OwnerDeclaration
from models.owner_details import OwnerDetails
from models.parcel_master import ParcelMaster
from models.property_details import PropertyDetails
from models.smart_addressing import SmartAddressing
from models.surveyor_remarks import SurveyorRemarks
from models.survey_information import SurveyInformation
from models.tax_related_information import TaxRelatedInformation
# from models.usage_details import UsageDetails
# from models.utility_connections import UtilityConnections
from models.utility_connections import UtilityConnections
from models.verification import Verification


load_dotenv()

IDENTIFIER_COLUMNS = ["parcel_no", "property_id", "existing_property_id"]

DATABASE_TRACKING_COLUMNS = {"id", "property_uid", "created_at", "updated_at"}

SURVEY_TIMESTAMP_HEADERS = [
    "survey_information.created_at",
    "survey_information.updated_at",
]

LAND_BUILDING_TIMESTAMP_HEADERS = [
    "land_building_area.created_at",
    "land_building_area.updated_at",
]

DOCUMENT_PREFIX = get_key(".env", "document_prefix") or ""

LINK_PATH_COLUMNS = {
    "file_path",
    "property_photo_path",
    "front_elevation_photo_path",
    "name_plate_photo_path",
}

# Columns that should be excluded from exports (photo/file link columns)
PHOTO_COLUMNS_TO_EXCLUDE = {
    "property_photo_captured",
    "name_plate_photo",
    "front_elevation_photo",
}

# Section-specific columns to exclude from export
SECTION_EXCLUDE_COLUMNS: dict[str, set[str]] = {
    "land_building_area": {"level_no", "area_type"},
}

SURVEY_SECTION_MODELS = [
    # ("parcel_master", ParcelMaster),
    # ===== SURVEY INFORMATION =====
    ("survey_information", SurveyInformation),
    # ===== PROPERTY & BUILDING DETAILS =====
    ("land_building_information", LandBuildingInformation),
    ("property_details", PropertyDetails),
    # ===== OWNER INFORMATION =====
    ("owner_details", OwnerDetails),
    # ===== TAX & ADMINISTRATIVE INFO =====
    ("tax_related_information", TaxRelatedInformation),
    ("utility_connections", UtilityConnections),
    # ===== LOCATION & VERIFICATION =====
    ("gis_information", GISInformation),
    ("smart_addressing", SmartAddressing),
    ("verification", Verification),
    # ===== SURVEYOR NOTES =====
    ("surveyor_remarks", SurveyorRemarks),
    # ("occupier_details", OccupierDetails),
    # ("usage_details", UsageDetails),
    # ("owner_declaration", OwnerDeclaration),
]

DOCUMENT_TYPE_COLUMNS = [
    ("aadhaar_copy", "Aadhaar Card"),
    ("electricity_bill", "Electricity Bill"),
    ("water_bill", "Water Bill"),
    ("sale_deed", "Sale Deed"),
    ("property_tax_receipt", "Property Tax Receipt"),
    ("building_permission", "Building Permission"),
    ("other_documents", "Other Documents"),
]

LAND_BUILDING_SECTION_MODELS = [
    ("land_building_information", LandBuildingInformation),
    ("land_building_area", LandBuildingArea),
]

SECTION_DISPLAY_NAMES = {
    "parcel_master": "Parcel Master",
    "survey_information": "Survey Information",
    "owner_details": "Owner Details",
    "occupier_details": "Occupier Details",
    "property_details": "Property Details",
    # "usage_details": "Usage Details",
    "tax_related_information": "Tax Related Information",
    "utility_connections": "Utility Connections",
    "gis_information": "GIS Information",
    "smart_addressing": "Smart Addressing",
    "verification": "Verification",
    "documents_collected": "Documents Collected",
    "surveyor_remarks": "Surveyor Remarks",
    # "owner_declaration": "Owner Declaration",
    "land_building_information": "Land & Building Information",
    "land_building_area": "Land & Building Area",
}

COLUMN_DISPLAY_NAMES = {
    "parcel_no": "Parcel No",
    "property_id": "Property ID",
    "existing_property_id": "Existing Property ID",
    "father_husband_name": "Father/Husband Name",
    "aadhaar_no": "Aadhaar No",
    "gps_latitude": "Property Latitude",
    "gps_longitude": "Property Longitude",
    "current_latitude": "Current Location Latitude",
    "current_longitude": "Current Location Longitude",
    "ddn_generated": "DDN Generated",
    "ddn_sticker_affixed": "DDN Sticker Affixed",
    "qr_code_affixed": "QR Code Affixed",
    "level_name": "Floor",
    "area": "Builtup Area",
}

COLUMN_DISPLAY_NAMES.update({
    column_name: display_name
    for column_name, display_name in DOCUMENT_TYPE_COLUMNS
})

# Computed columns
COMPUTED_COLUMNS = [
    "open_area",
    "floor_details",
    "verification_summary",
    "total_document_size_mb",
]
COMPUTED_COLUMN_NAMES = {
    "open_area": "Open Area",
    "floor_details": "Floor Details",
    "verification_summary": "Verification",
    "total_document_size_mb": "Total Document Size (MB)",
}
COLUMN_DISPLAY_NAMES.update(COMPUTED_COLUMN_NAMES)

# Survey information display names
COLUMN_DISPLAY_NAMES.update({
    "survey_id": "Survey ID",
    "survey_date": "Survey Date",
    "surveyor_name": "Surveyor Name",
    "surveyor_id": "Surveyor ID",
    "property_location": "Property Location",
    "tax_rate_zone": "Tax Rate Zone",
    "zone": "Zone",
    "ward_no": "Ward No",
    "colony_locality": "Colony/Locality",
    "street_road_name": "Street/Road Name",
    "lane_no": "Lane No",
    "digital_door_number": "Digital Door Number",
})

# Land/building fields to show on survey sheet
COLUMN_DISPLAY_NAMES.update({
    "plot_area": "Plot Area",
    "plinth_area": "Plinth Area",
})

# Utility connection display names
COLUMN_DISPLAY_NAMES.update({
    "is_water_connection": "Water Connection",
    "sewerage_type": "Sewerage Type",
    "door_to_door_collection": "Door to Door Collection",
    "electricity_consumer_no": "Electricity Consumer",
    "gas_connection": "Gas Connection",
})

VERIFICATION_FLAG_DISPLAY_NAMES = {
    "unassessed_property": "Unassessed Property",
    "under_assessed_property": "Under Assessed Property",
    "property_use_changed": "Property Use Changed",
    "additional_floor_constructed": "Additional Floor Constructed",
    "boundary_changed": "Boundary Changed",
    "ownership_changed": "Ownership Changed",
    "demolished_property": "Demolished Property",
    "new_property": "New Property",
}


# Preferred column ordering per section (columns listed first, remaining columns follow)
SECTION_COLUMN_PREFERRED_ORDER: dict[str, list[str]] = {
    "survey_information": [
        "survey_id",
        "survey_date",
        "surveyor_id",
        "surveyor_name",
        "property_location",
        "zone",
        "ward_no",
        "colony_locality",
        "street_road_name",
        "lane_no",
        "digital_door_number",
        "tax_rate_zone",
        "gps_latitude",
        "gps_longitude",
    ],
    "land_building_information": [
        "total_builtup_area",
        "plot_area",
        "plinth_area",
        "year_of_construction",
        "building_age",
    ],
    "property_details": [
        "property_type",
        "property_sub_type",
        "building_permission_available",
        "latitude",
        "longitude",
    ],
    "owner_details": [
        "owner_name",
        "father_husband_name",
        "aadhaar_no",
        "mobile_number",
        "alternate_mobile",
        "email_id",
        "gender",
    ],
    "land_building_area": [
        "level_name",
        "area",
        "usage_type",
        "usage_factor",
        "construction_type",
        "roof_type",
        "tenant_name",
        "tenant_mobile_number",
        "number_of_shops",
        "tenant_since",
    ],
}


def generate_survey_land_building_excel(
    db: Session,
    output_path: str | Path = " Complete_Property_Details.xlsx",
    updated_at_from: str | date | datetime | None = None,
    updated_at_to: str | date | datetime | None = None,
) -> Path:
    """Generate complete survey data in two Excel sheets."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    workbook = Workbook()
    survey_sheet = workbook.active
    survey_sheet.title = "Property Details"
    land_sheet = workbook.create_sheet("Land & Building Details")
    documents_sheet = workbook.create_sheet("Documents")

    _write_sheet(
        survey_sheet,
        _survey_headers(),
        _survey_rows(db, updated_at_from=updated_at_from, updated_at_to=updated_at_to),
    )
    _write_sheet(
        land_sheet,
        _land_building_headers(),
        _land_building_rows(db, updated_at_from=updated_at_from, updated_at_to=updated_at_to),
    )

    _write_sheet(
        documents_sheet,
        _documents_headers(),
        _documents_rows(db, updated_at_from=updated_at_from, updated_at_to=updated_at_to),
    )

    workbook.save(output_path)
    return output_path


def generate_excel_file(
    db: Session,
    output_path: str | Path = " Complete_Property_Details.xlsx",
) -> Path:
    return generate_survey_land_building_excel(db=db, output_path=output_path)


def _survey_headers() -> list[str]:
    document_headers = [f"documents_collected.{column_name}" for column_name, _ in DOCUMENT_TYPE_COLUMNS]

    final_headers = [
        "parcel_no",
        "property_id",
        "existing_property_id",
        "survey_information.survey_id",
        "survey_information.survey_date",
        "survey_information.surveyor_id",
        "survey_information.surveyor_name",
        "survey_information.zone",
        "survey_information.ward_no",
        "survey_information.colony_locality",
        "survey_information.street_road_name",
        "survey_information.lane_no",
        "survey_information.tax_rate_zone",
        "survey_information.property_location",
        "land_building_information.plot_area",
        "land_building_information.plinth_area",
        "land_building_information.total_builtup_area",
        "open_area",
        "owner_details.owner_name",
        "owner_details.father_husband_name",
        "owner_details.mobile_number",
        "owner_details.alternate_mobile",
        "owner_details.email",
        "owner_details.correspondence_address",
        "owner_details.pincode",
        "property_details.building_permission_available",
        "property_details.property_status",
        "property_details.property_ownership",
        "land_building_information.year_of_construction",
        "land_building_information.building_age",
        "floor_details",
        "tax_related_information.existing_property_tax_no",
        "tax_related_information.tax_paid_till",
        "tax_related_information.outstanding_tax",
        "tax_related_information.exempted_property",
        "tax_related_information.exemption_category",
        "utility_connections.is_water_connection",
        "utility_connections.sewerage_type",
        "utility_connections.door_to_door_collection",
        "utility_connections.electricity_consumer_no",
        "utility_connections.gas_connection",
        "gis_information.gis_property_polygon_available",
        "gis_information.property_boundary_verified",
        "gis_information.geo_tag_completed",
        "gis_information.property_photo_path",
        "gis_information.front_elevation_photo_path",
        "gis_information.name_plate_photo_path",
        "survey_information.digital_door_number",
        "smart_addressing.ddn_generated",
        "smart_addressing.ddn_sticker_affixed",
        "smart_addressing.qr_code_affixed",
        "smart_addressing.street_code",
        "smart_addressing.building_sequence_no",
        "verification_summary",
        "owner_details.aadhaar_no",
        *document_headers,
        "surveyor_remarks.surveyor_remarks",
        "survey_information.gps_latitude",
        "survey_information.gps_longitude",
        "survey_information.current_latitude",
        "survey_information.current_longitude",
        "total_document_size_mb",
    ]

    # Filter out any of those we couldn't find in models (keep only unique)
    final_headers = [h for i, h in enumerate(final_headers) if h and h not in final_headers[:i]]

    return final_headers + SURVEY_TIMESTAMP_HEADERS


def _land_building_headers() -> list[str]:
    return [
        "parcel_no",
        "property_id",
        "existing_property_id",
        "land_building_area.level_name",
        "land_building_area.area",
        "land_building_area.usage_type",
        "land_building_area.usage_factor",
        "land_building_area.construction_type",
        "land_building_area.roof_type",
        "land_building_area.tenant_name",
        "land_building_area.tenant_mobile_number",
        "land_building_area.number_of_shops",
        "land_building_area.tenant_since",
        "land_building_area.surveyor_id",
        *LAND_BUILDING_TIMESTAMP_HEADERS,
    ]


def _prefixed_headers(section_models: list[tuple[str, Any]]) -> list[str]:
    headers = IDENTIFIER_COLUMNS.copy()
    for section_name, model in section_models:
        # gather columns preserving model order
        model_columns = [c.name for c in model.__table__.columns]
        filtered = [c for c in model_columns if _should_export_column(section_name, c)]

        # apply preferred ordering for this section, if any
        preferred = SECTION_COLUMN_PREFERRED_ORDER.get(section_name, [])
        ordered: list[str] = []
        for col in preferred:
            if col in filtered:
                ordered.append(col)
        # append any remaining columns preserving original order
        for col in filtered:
            if col not in ordered:
                ordered.append(col)

        for col in ordered:
            headers.append(f"{section_name}.{col}")
    return headers


def _documents_headers() -> list[str]:
    # Ensure identifier columns are always present and mandatory
    headers = IDENTIFIER_COLUMNS.copy()
    headers.extend([
        "documents_collected.document_type",
        "documents_collected.file_path",
        "documents_collected.created_at",
        "documents_collected.updated_at",
    ])
    return headers


def _documents_rows(
    db: Session,
    updated_at_from: str | date | datetime | None = None,
    updated_at_to: str | date | datetime | None = None,
) -> list[dict[str, Any]]:
    headers = _documents_headers()
    start_dt, end_dt = _normalize_updated_at_range(updated_at_from, updated_at_to)
    docs_query = db.query(DocumentsCollected).join(
        SurveyInformation,
        SurveyInformation.property_uid == DocumentsCollected.property_uid,
    )
    docs_query = _filter_present_survey_id(docs_query)
    if start_dt is not None:
        docs_query = docs_query.filter(DocumentsCollected.updated_at >= start_dt)
    if end_dt is not None:
        docs_query = docs_query.filter(DocumentsCollected.updated_at <= end_dt)
    docs = docs_query.order_by(DocumentsCollected.id).all()
    if not docs:
        return []

    # Prefetch parcels for the documents to avoid N+1 queries
    property_uids = {d.property_uid for d in docs if d.property_uid}
    parcels_by_uid: dict[str, ParcelMaster] = {}
    if property_uids:
        for p in db.query(ParcelMaster).filter(ParcelMaster.property_uid.in_(list(property_uids))).all():
            parcels_by_uid[p.property_uid] = p

    rows: list[dict[str, Any]] = []
    for doc in docs:
        parcel = parcels_by_uid.get(doc.property_uid)
        if parcel:
            row = _identifier_values(parcel)
        else:
            row = {key: None for key in IDENTIFIER_COLUMNS}

        row.update(
            _section_values(
                section_objects={"documents_collected": doc},
                headers=headers,
            )
        )

        rows.append(row)

    return rows


def _should_export_column(section_name: str, column_name: str) -> bool:
    if column_name in IDENTIFIER_COLUMNS:
        return False
    if column_name in DATABASE_TRACKING_COLUMNS:
        return False
    # Section-specific excludes
    if SECTION_EXCLUDE_COLUMNS.get(section_name) and column_name in SECTION_EXCLUDE_COLUMNS[section_name]:
        return False
    if column_name in PHOTO_COLUMNS_TO_EXCLUDE:
        return False
    return True


def _survey_rows(
    db: Session,
    updated_at_from: str | date | datetime | None = None,
    updated_at_to: str | date | datetime | None = None,
) -> list[dict[str, Any]]:
    headers = _survey_headers()
    start_dt, end_dt = _normalize_updated_at_range(updated_at_from, updated_at_to)
    parcels_query = db.query(ParcelMaster).join(
        SurveyInformation,
        SurveyInformation.property_uid == ParcelMaster.property_uid,
    )
    parcels_query = _filter_present_survey_id(parcels_query)
    if start_dt is not None:
        parcels_query = parcels_query.filter(ParcelMaster.updated_at >= start_dt)
    if end_dt is not None:
        parcels_query = parcels_query.filter(ParcelMaster.updated_at <= end_dt)
    parcels = parcels_query.order_by(ParcelMaster.created_at, ParcelMaster.property_uid).all()
    section_data = {
        section_name: _rows_by_property_uid(db, model)
        for section_name, model in SURVEY_SECTION_MODELS
        if model is not ParcelMaster
    }
    section_data["documents_collected"] = _rows_by_property_uid(db, DocumentsCollected)
    section_data["land_building_area"] = _rows_by_property_uid(db, LandBuildingArea)

    return [
        _complete_survey_row(
            parcel=parcel,
            headers=headers,
            section_data=section_data,
        )
        for parcel in parcels
    ]


def _land_building_rows(
    db: Session,
    updated_at_from: str | date | datetime | None = None,
    updated_at_to: str | date | datetime | None = None,
) -> list[dict[str, Any]]:
    headers = _land_building_headers()
    start_dt, end_dt = _normalize_updated_at_range(updated_at_from, updated_at_to)
    parcels_query = db.query(ParcelMaster).join(
        SurveyInformation,
        SurveyInformation.property_uid == ParcelMaster.property_uid,
    )
    parcels_query = _filter_present_survey_id(parcels_query)
    if start_dt is not None:
        parcels_query = parcels_query.filter(ParcelMaster.updated_at >= start_dt)
    if end_dt is not None:
        parcels_query = parcels_query.filter(ParcelMaster.updated_at <= end_dt)
    parcels = parcels_query.order_by(ParcelMaster.created_at, ParcelMaster.property_uid).all()
    land_building_info_by_uid = _rows_by_property_uid(db, LandBuildingInformation)
    land_building_areas_by_uid = _rows_by_property_uid(db, LandBuildingArea)
    rows = []

    for parcel in parcels:
        land_building_info = _single_or_many_values(
            land_building_info_by_uid.get(parcel.property_uid, [])
        )
        land_building_areas = land_building_areas_by_uid.get(parcel.property_uid, [])
        if not land_building_areas:
            rows.append(
                _land_building_row(
                    parcel=parcel,
                    land_building_info=land_building_info,
                    land_building_area=None,
                    headers=headers,
                )
            )
            continue

        for land_building_area in land_building_areas:
            rows.append(
                _land_building_row(
                    parcel=parcel,
                    land_building_info=land_building_info,
                    land_building_area=land_building_area,
                    headers=headers,
                )
            )

    return rows


def _filter_present_survey_id(query: Any) -> Any:
    return query.filter(
        SurveyInformation.survey_id.isnot(None),
        func.trim(SurveyInformation.survey_id) != "",
    )


def _complete_survey_row(
    parcel: ParcelMaster,
    headers: list[str],
    section_data: dict[str, dict[str, list[Any]]],
) -> dict[str, Any]:
    row = _identifier_values(parcel)
    section_objects = {
        "parcel_master": parcel,
    }
    for section_name, rows_by_uid in section_data.items():
        if section_name == "documents_collected":
            section_objects[section_name] = _document_values_for_property(
                rows_by_uid.get(parcel.property_uid, [])
            )
        elif section_name == "land_building_area":
            land_building_area_rows = rows_by_uid.get(parcel.property_uid, [])
            section_objects[section_name] = _floor_details_for_property(land_building_area_rows)
            section_objects["land_building_area_rows"] = land_building_area_rows
        else:
            section_objects[section_name] = _single_or_many_values(
                rows_by_uid.get(parcel.property_uid, [])
            )

    row.update(
        _section_values(
            section_objects=section_objects,
            headers=headers,
        )
    )

    # Add computed columns
    land_building_info = section_objects.get("land_building_information")
    row["open_area"] = _calculate_open_area(
        land_building_info,
        section_objects.get("land_building_area_rows", []),
    )
    row["floor_details"] = section_objects.get("land_building_area", {}).get("floor_details")
    row["verification_summary"] = _verification_summary_for_property(
        section_objects.get("verification")
    )

    document_rows = section_data.get("documents_collected", {}).get(parcel.property_uid, [])
    gis_rows = section_data.get("gis_information", {}).get(parcel.property_uid, [])
    row["total_document_size_mb"] = _calculate_total_document_size_mb(
        document_rows=document_rows,
        gis_rows=gis_rows,
    )

    return row


def _land_building_row(
    parcel: ParcelMaster,
    land_building_info: Any,
    land_building_area: LandBuildingArea | None,
    headers: list[str],
) -> dict[str, Any]:
    row = _identifier_values(parcel)
    row.update(
        _section_values(
            section_objects={
                "land_building_information": land_building_info,
                "land_building_area": land_building_area,
            },
            headers=headers,
        )
    )
    return row


def _rows_by_property_uid(db: Session, model: Any) -> dict[str, list[Any]]:
    grouped_rows = defaultdict(list)
    for row in db.query(model).order_by(model.id).all():
        if row.property_uid:
            grouped_rows[row.property_uid].append(row)
    return dict(grouped_rows)


def _single_or_many_values(rows: list[Any]) -> Any:
    if not rows:
        return None
    if len(rows) == 1:
        return rows[0]
    return rows


def _identifier_values(parcel: ParcelMaster) -> dict[str, Any]:
    return {
        "parcel_no": _excel_value(parcel.parcel_no),
        "property_id": _excel_value(parcel.property_id),
        "existing_property_id": _excel_value(parcel.existing_property_id),
    }


def _section_values(
    section_objects: dict[str, Any],
    headers: list[str],
) -> dict[str, Any]:
    row = {}
    for header in headers:
        if header in IDENTIFIER_COLUMNS:
            continue
        if header in COMPUTED_COLUMNS:
            # Computed columns are already set in _complete_survey_row, skip here
            continue
        section_name, column_name = header.split(".", 1)
        section_obj = section_objects.get(section_name)
        value = _section_column_value(section_obj, column_name)
        row[header] = _excel_value(value)
    return row


def _section_column_value(section_obj: Any, column_name: str) -> Any:
    if not section_obj:
        return None
    if isinstance(section_obj, dict):
        return _path_value(column_name, section_obj.get(column_name))
    if isinstance(section_obj, list):
        values = [
            _path_value(column_name, _excel_value(getattr(row, column_name, None)))
            for row in section_obj
            if getattr(row, column_name, None) not in (None, "")
        ]
        return " | ".join(str(value) for value in values)
    utility_value = _utility_connection_value(section_obj, column_name)
    if utility_value is not None:
        return utility_value
    return _path_value(column_name, getattr(section_obj, column_name, None))


def _utility_connection_value(section_obj: Any, column_name: str) -> Any:
    utility_columns = {
        "is_water_connection": ("is_water_connection", "water_connection_no"),
        "sewerage_type": ("sewer_connection", "sewerage_type"),
        "door_to_door_collection": ("door_to_door_collection", "door_collection_type"),
        "electricity_consumer_no": ("is_electricity_connection", "electricity_consumer_no"),
        "gas_connection": ("gas_connection", "gas_connection_no"),
    }
    if not isinstance(section_obj, UtilityConnections) or column_name not in utility_columns:
        return None

    flag_column, value_column = utility_columns[column_name]
    if not _is_yes_value(getattr(section_obj, flag_column, None)):
        return "No"

    value = getattr(section_obj, value_column, None)
    return value if value not in (None, "") else None


def _is_yes_value(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"yes", "y", "true", "1"}


def _document_values_for_property(rows: list[DocumentsCollected]) -> dict[str, Any]:
    values: dict[str, Any] = {column_name: None for column_name, _ in DOCUMENT_TYPE_COLUMNS}
    grouped_paths: dict[str, list[str]] = defaultdict(list)

    for row in rows:
        if not row.document_type or not getattr(row, "file_path", None):
            continue
        grouped_paths[row.document_type].append(row.file_path)

    for column_name, _ in DOCUMENT_TYPE_COLUMNS:
        paths = [
            _prefix_document_path(path)
            for path in grouped_paths.get(column_name, [])
            if path not in (None, "")
        ]
        if paths:
            values[column_name] = " | ".join(str(path) for path in paths)

    return values


def _floor_details_for_property(rows: list[LandBuildingArea]) -> dict[str, Any]:
    """Aggregate floor/area details with </br> separator for multiple floors."""
    if not rows:
        return {"floor_details": None}

    floor_strs = []
    for row in rows:
        parts = []
        if row.level_name:
            parts.append(f"Floor: {row.level_name}")
        if row.area:
            parts.append(f"Area: {row.area}")
        if row.usage_type:
            parts.append(f"Usage: {row.usage_type}")
        if row.construction_type:
            parts.append(f"Construction: {row.construction_type}")
        if row.roof_type:
            parts.append(f"Roof: {row.roof_type}")
        if parts:
            floor_strs.append(", ".join(parts))

    if floor_strs:
        return {"floor_details": "</br>".join(floor_strs)}
    return {"floor_details": None}


def _calculate_open_area(land_building_info: Any, land_building_areas: list[LandBuildingArea]) -> Any:
    """Calculate open area as Plot Area - Ground Floor area."""
    if not land_building_info:
        return None

    plot_area = getattr(land_building_info, "plot_area", None)
    ground_floor_area = _ground_floor_area(land_building_areas)

    if plot_area and ground_floor_area is not None:
        try:
            result = float(plot_area) - ground_floor_area
            return result if result >= 0 else None
        except (TypeError, ValueError):
            return None
    return None


def _verification_summary_for_property(verification: Any) -> str | None:
    if not verification:
        return None

    verification_rows = verification if isinstance(verification, list) else [verification]
    selected_flags = [
        display_name
        for column_name, display_name in VERIFICATION_FLAG_DISPLAY_NAMES.items()
        if any(getattr(row, column_name, None) for row in verification_rows)
    ]
    return " | ".join(selected_flags) if selected_flags else None


def _calculate_total_document_size_mb(
    document_rows: list[Any] | None = None,
    gis_rows: list[Any] | None = None,
    property_uid: str | None = None,
    section_data: dict[str, dict[str, list[Any]]] | None = None,
) -> float:
    total_bytes = 0

    if section_data is not None and property_uid is not None:
        document_rows = section_data.get("documents_collected", {}).get(property_uid, document_rows or [])
        gis_rows = section_data.get("gis_information", {}).get(property_uid, gis_rows or [])

    for document_row in document_rows or []:
        file_path = getattr(document_row, "file_path", None)
        if not file_path:
            continue
        size = _get_file_size_bytes(file_path)
        if size is not None:
            total_bytes += size

    for gis_row in gis_rows or []:
        for field in (
            "property_photo_path",
            "front_elevation_photo_path",
            "name_plate_photo_path",
        ):
            file_path = getattr(gis_row, field, None)
            if not file_path:
                continue
            size = _get_file_size_bytes(file_path)
            if size is not None:
                total_bytes += size

    return round(total_bytes / (1024 * 1024), 2)


def _get_file_size_bytes(file_path: Any) -> int | None:
    if file_path is None:
        return None

    path_value = str(file_path).strip()
    if not path_value:
        return None

    if path_value.startswith(("http://", "https://")):
        return None

    candidates = []
    normalized_path = path_value.replace("\\", "/")

    if Path(normalized_path).is_absolute():
        candidates.append(Path(normalized_path))
    else:
        project_root = Path(__file__).resolve().parent.parent
        candidates.extend([
            project_root / normalized_path,
            project_root / normalized_path.lstrip("./"),
            Path.cwd() / normalized_path,
        ])

    for candidate in candidates:
        if candidate.exists() and candidate.is_file():
            return candidate.stat().st_size

    return None


def _ground_floor_area(land_building_areas: list[LandBuildingArea]) -> float | None:
    total = 0.0
    found_ground_floor = False
    for row in land_building_areas:
        level_no = getattr(row, "level_no", None)
        level_name = (getattr(row, "level_name", None) or "").strip().lower()
        if level_no == 0 or level_name in {"ground", "ground floor", "gf", "g"}:
            try:
                total += float(getattr(row, "area", None))
                found_ground_floor = True
            except (TypeError, ValueError):
                continue
    return total if found_ground_floor else None


def _path_value(column_name: str, value: Any) -> Any:
    if column_name not in LINK_PATH_COLUMNS:
        return value
    return _prefix_document_path(value)


def _prefix_document_path(path: Any) -> Any:
    if not path:
        return path

    path = str(path)
    if path.startswith(("http://", "https://")):
        return path

    return f"{DOCUMENT_PREFIX}{path}"


def _write_sheet(sheet: Any, headers: list[str], rows: list[dict[str, Any]]) -> None:
    sheet.append(_display_headers(headers))

    for row in rows:
        sheet.append([row.get(header) for header in headers])

    _apply_hyperlinks(sheet)
    _format_sheet(sheet)


def _display_headers(headers: list[str]) -> list[str]:
    return [_display_header(header) for header in headers]


def _display_header(header: str) -> str:
    if header in IDENTIFIER_COLUMNS:
        return COLUMN_DISPLAY_NAMES.get(header, _title_from_name(header))
    
    if header in COMPUTED_COLUMNS:
        return COMPUTED_COLUMN_NAMES.get(header, _title_from_name(header))

    if "." not in header:
        # Fallback for unexpected formats
        return COLUMN_DISPLAY_NAMES.get(header, _title_from_name(header))
    
    section_name, column_name = header.split(".", 1)
    # For document columns, use the display name directly
    if section_name == "documents_collected":
        return COLUMN_DISPLAY_NAMES.get(column_name, _title_from_name(column_name))
    # For other sections, use column display name
    column_display = COLUMN_DISPLAY_NAMES.get(column_name, _title_from_name(column_name))
    return f"{column_display}"


def _title_from_name(name: str) -> str:
    return name.replace("_", " ").title()


def _format_sheet(sheet: Any) -> None:
    header_fill = PatternFill("solid", fgColor="D9EAF7")
    header_font = Font(bold=True)

    for cell in sheet[1]:
        cell.fill = header_fill
        cell.font = header_font

    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions

    for column_cells in sheet.columns:
        column_letter = get_column_letter(column_cells[0].column)
        max_length = max(
            len(str(cell.value)) if cell.value is not None else 0
            for cell in column_cells
        )
        sheet.column_dimensions[column_letter].width = min(max(max_length + 2, 12), 45)


def _apply_hyperlinks(sheet: Any) -> None:
    hyperlink_font = Font(color="0563C1", underline="single")

    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            if isinstance(cell.value, str) and cell.value.startswith(("http://", "https://")):
                cell.hyperlink = cell.value.split(" | ", 1)[0]
                cell.font = hyperlink_font


def _excel_value(value: Any) -> Any:
    if value is None:
        return None

    if isinstance(value, bool):
        return "Yes" if value else "No"

    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, datetime):
        # Remove timezone information
        if value.tzinfo is not None:
            value = value.replace(tzinfo=None)
        return value

    if isinstance(value, date):
        return value

    return value


def _normalize_updated_at_range(
    updated_at_from: str | date | datetime | None,
    updated_at_to: str | date | datetime | None,
) -> tuple[datetime | None, datetime | None]:
    start_dt = _coerce_date_boundary(updated_at_from, is_end=False)
    end_dt = _coerce_date_boundary(updated_at_to, is_end=True)

    if start_dt is not None and end_dt is not None and start_dt > end_dt:
        raise ValueError("updated_at_from must be earlier than or equal to updated_at_to")

    return start_dt, end_dt


def _coerce_date_boundary(value: str | date | datetime | None, is_end: bool) -> datetime | None:
    if value in (None, ""):
        return None

    if isinstance(value, datetime):
        return value

    if isinstance(value, date):
        boundary = time.max if is_end else time.min
        return datetime.combine(value, boundary)

    parsed_value = str(value).strip()
    if not parsed_value:
        return None

    parsed_date = date.fromisoformat(parsed_value[:10])
    boundary = time.max if is_end else time.min
    return datetime.combine(parsed_date, boundary)
