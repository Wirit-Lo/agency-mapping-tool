"""Apply small, version-controlled exceptions to enriched agency data."""
from __future__ import annotations

import json
import os


_DEFAULT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "overrides",
    "agency_scheme.json",
)

_STATIC_OBJECTS_PATH = os.path.join(os.path.dirname(_DEFAULT_PATH), "static_objects.json")
_END_MARKER = "#ReplaceWebObjectsEnd"


def _object_path(line: str) -> str:
    return line.split(">>", 1)[0]


def apply_static_objects(outputs: dict[str, str], path: str = _STATIC_OBJECTS_PATH) -> list[str]:
    """Add fixed WebObject lines for Open services that have no data in the
    source Excel (keyed by service id, then output file name). A line whose
    <Path:...> the generated file already has is skipped, so once the service
    is back in the Excel the generated version wins. Returns the ids applied."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        static = json.load(fh)
    applied: list[str] = []
    for service_id, files in static.items():
        added = False
        for file_name, lines in files.items():
            if file_name.startswith("_") or file_name not in outputs:
                continue
            content = outputs[file_name]
            existing = {_object_path(l) for l in content.split("\n") if l.startswith("<Object:")}
            new = [l for l in lines if _object_path(l) not in existing]
            if new:
                head, _, _ = content.rpartition(_END_MARKER)
                outputs[file_name] = head + "\n".join(new) + "\n" + _END_MARKER
                added = True
        if added:
            applied.append(service_id)
    return applied

_ALLOWED_FIELDS = {
    "WorkflowId",
    "PrimaryBarcode",
    "SchemeIdStart",
    "SchemeIdString",
    "EmitActualCopy",
    "ExtraSchemeIdStrings",
    "MenuScanAnyPrefix",
    "ExtraBarcodes",
}


def apply_agency_scheme_overrides(agency_data, path: str = _DEFAULT_PATH) -> list[str]:
    """Apply overrides by service id and return the ids that were changed."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        overrides = json.load(fh)
    if not isinstance(overrides, dict):
        raise ValueError("Agency scheme overrides must be a JSON object keyed by service id.")

    by_id = {agency.ObjectId: agency for agency in agency_data}
    applied: list[str] = []
    for service_id, values in overrides.items():
        if not isinstance(values, dict):
            raise ValueError(f"Agency scheme override {service_id} must be an object.")
        unknown = set(values) - _ALLOWED_FIELDS
        if unknown:
            raise ValueError(f"Unsupported override fields for {service_id}: {sorted(unknown)}")
        # A source snapshot may legitimately contain only a subset of services.
        if service_id not in by_id:
            continue
        agency = by_id[service_id]
        for field, value in values.items():
            setattr(agency, field, value)
        applied.append(service_id)
    return applied
