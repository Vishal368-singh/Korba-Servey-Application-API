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
from models.verification import Verification


load_dotenv()

IDENTIFIER_COLUMNS = ["parcel_no", "property_id", "existing_property_id"]

DATABASE_TRACKING_COLUMNS = {"id", "property_uid", "created_at", "updated_at"}

SURVEY_TIMESTAMP_HEADERS = [
    "survey_information.created_at",
    "survey_information.updated_at",
]

LAND_BUILDING_TIMESTAMP_HEADERS = [
    "land_building_information.created_at",
    "land_building_information.updated_at",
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
    # ===== LOCATION & VERIFICATION =====
    ("gis_information", GISInformation),
    ("smart_addressing", SmartAddressing),
    ("verification", Verification),
    # ===== SURVEYOR NOTES =====
    ("surveyor_remarks", SurveyorRemarks),
    # ("occupier_details", OccupierDetails),
    # ("usage_details", UsageDetails),
    # ("utility_connections", UtilityConnections),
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
    "gps_latitude": "GPS Latitude",
    "gps_longitude": "GPS Longitude",
    "ddn_generated": "DDN Generated",
    "ddn_sticker_affixed": "DDN Sticker Affixed",
    "qr_code_affixed": "QR Code Affixed",
    "level_name": "Floor",
}

COLUMN_DISPLAY_NAMES.update({
    column_name: display_name
    for column_name, display_name in DOCUMENT_TYPE_COLUMNS
})

# Computed columns
COMPUTED_COLUMNS = ["open_area", "floor_details"]
COMPUTED_COLUMN_NAMES = {
    "open_area": "Open Area",
    "floor_details": "Floor Details",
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
    output_path: str | Path = "survey_Data.xlsx",
    updated_at_from: str | date | datetime | None = None,
    updated_at_to: str | date | datetime | None = None,
) -> Path:
    """Generate complete survey data in two Excel sheets."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    workbook = Workbook()
    survey_sheet = workbook.active
    survey_sheet.title = "Survey Information"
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
    output_path: str | Path = "survey_Data.xlsx",
) -> Path:
    return generate_survey_land_building_excel(db=db, output_path=output_path)


def _survey_headers() -> list[str]:
    headers = _prefixed_headers(SURVEY_SECTION_MODELS)

    # Build a clean header list without duplicates
    seen = set()
    clean_headers: list[str] = []
    for h in headers:
        if h not in seen:
            clean_headers.append(h)
            seen.add(h)

    # Remove movable columns so we can place them in the requested order.
    plot_col = "land_building_information.plot_area"
    plinth_col = "land_building_information.plinth_area"
    total_builtup_col = "land_building_information.total_builtup_area"
    building_age_col = "land_building_information.building_age"
    gps_lat = "survey_information.gps_latitude"
    gps_lng = "survey_information.gps_longitude"

    for col in (plot_col, plinth_col, "open_area", "floor_details", gps_lat, gps_lng):
        if col in clean_headers:
            clean_headers.remove(col)

    document_headers = [f"documents_collected.{column_name}" for column_name, _ in DOCUMENT_TYPE_COLUMNS]

    clean_headers = _insert_after(
        clean_headers,
        total_builtup_col,
        [plot_col, plinth_col, "open_area"],
    )
    clean_headers = _insert_after(clean_headers, building_age_col, ["floor_details"])

    # Append document and GPS columns before the timestamp columns.
    final_headers = clean_headers + document_headers + [gps_lat, gps_lng]

    # Filter out any of those we couldn't find in models (keep only unique)
    final_headers = [h for i, h in enumerate(final_headers) if h and h not in final_headers[:i]]

    return final_headers + SURVEY_TIMESTAMP_HEADERS


def _insert_after(headers: list[str], target: str, columns: list[str]) -> list[str]:
    insert_at = headers.index(target) + 1 if target in headers else len(headers)
    return headers[:insert_at] + columns + headers[insert_at:]


def _land_building_headers() -> list[str]:
    return _prefixed_headers(LAND_BUILDING_SECTION_MODELS) + LAND_BUILDING_TIMESTAMP_HEADERS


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
    docs_query = db.query(DocumentsCollected)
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
    parcels_query = db.query(ParcelMaster)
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
    parcels_query = db.query(ParcelMaster)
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
    return _path_value(column_name, getattr(section_obj, column_name, None))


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
