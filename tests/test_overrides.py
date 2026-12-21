import json

import pytest

from app.models.raw import AgencyRawData
from app.overrides import apply_agency_scheme_overrides
from app.serialize.webobjects import serialize_agency_scheme


def test_override_replaces_values_and_emits_actual(tmp_path):
    agency = AgencyRawData(
        ObjectId="30078", SchemeName="30078", SchemeDescription="DPost",
        AccountCode="30078", AllowInvokeList=1, PrimaryBarcode="Barcode_30078",
        TxnType="AgencySaleOnline", ExtractId="AgencyPayment", AllowInvokeButton=1,
    )
    path = tmp_path / "overrides.json"
    path.write_text(json.dumps({"30078": {
        "WorkflowId": "THP.Counters.Agency.CODBlue30078",
        "EmitActualCopy": True,
    }}), encoding="utf-8")

    assert apply_agency_scheme_overrides([agency], str(path)) == ["30078"]
    lines = serialize_agency_scheme(agency)
    assert len(lines) == 2
    assert "<WorkflowId:THP.Counters.Agency.CODBlue30078>" in lines[0]
    assert lines[0].index("<WorkflowId:") < lines[0].index("<StartDate:") if "<StartDate:" in lines[0] else True
    assert "/30078_Actual>" in lines[1]
    assert "<AllowInvokeList:0>" in lines[1]
    assert "<WorkflowId:" not in lines[1]


def test_unknown_override_field_fails(tmp_path):
    path = tmp_path / "overrides.json"
    path.write_text('{"30078": {"TypoField": "x"}}', encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported override fields"):
        apply_agency_scheme_overrides([AgencyRawData(ObjectId="30078")], str(path))


def test_extra_scheme_id_strings_emit_hidden_copy_of_same_service(tmp_path):
    agency = AgencyRawData(
        ObjectId="52043", SchemeName="52043", AccountCode="52043",
        AllowInvokeList=1, PrimaryBarcode="Barcode_52043",
        SchemeIdStart=2, SchemeIdString="010753600140100",
    )
    path = tmp_path / "overrides.json"
    path.write_text(json.dumps({"52043": {
        "ExtraSchemeIdStrings": ["010753700001700"],
    }}), encoding="utf-8")

    assert apply_agency_scheme_overrides([agency], str(path)) == ["52043"]
    lines = serialize_agency_scheme(agency)
    assert len(lines) == 2
    assert "/52043>" in lines[0] and "<SchemeIdString:010753600140100>" in lines[0]
    assert "<AllowInvokeList:1>" in lines[0]
    assert "/52043_2>" in lines[1]
    assert "<SchemeName:52043>" in lines[1]
    assert "<AccountCode:52043>" in lines[1]
    assert "<AllowInvokeList:0>" in lines[1]
    assert "<PrimaryBarcode:Barcode_52043><SchemeIdStart:2><SchemeIdString:010753700001700>" in lines[1]


def test_menu_scan_any_prefix_emits_secondary_menu_and_hidden_prefix_copies(tmp_path):
    agency = AgencyRawData(
        ObjectId="52043", SchemeName="52043", AccountCode="52043",
        AllowInvokeList=1, PrimaryBarcode="Barcode_52043",
        SchemeIdStart=2, SchemeIdString="010753600140100",
    )
    path = tmp_path / "overrides.json"
    path.write_text(json.dumps({"52043": {
        "ExtraSchemeIdStrings": ["010753700001700"],
        "MenuScanAnyPrefix": True,
    }}), encoding="utf-8")

    assert apply_agency_scheme_overrides([agency], str(path)) == ["52043"]
    lines = serialize_agency_scheme(agency)
    assert len(lines) == 3
    menu, first, second = lines
    assert "/52043>" in menu and "<AllowInvokeList:1>" in menu
    assert "<SchemeIdString:52043><SecondaryBarcodes:<BarcodeDetailName:Barcode_52043>>" in menu
    assert "<PrimaryBarcode:" not in menu
    for line, oid, prefix in ((first, "52043_1", "010753600140100"),
                              (second, "52043_2", "010753700001700")):
        assert f"/{oid}>" in line
        assert "<SchemeName:52043>" in line and "<AccountCode:52043>" in line
        assert "<AllowInvokeList:0>" in line
        assert f"<PrimaryBarcode:Barcode_52043><SchemeIdStart:2><SchemeIdString:{prefix}>" in line


def test_extra_barcodes_emit_hidden_scheme_with_own_parsing(tmp_path):
    from types import SimpleNamespace
    from app.serialize.webobjects import extra_barcode_objects

    agency = AgencyRawData(
        ObjectId="50961", SchemeName="50961", AccountCode="50961",
        AllowInvokeList=1, PrimaryBarcode="Barcode_50961",
        SchemeIdStart=2, SchemeIdString="099400016485800",
    )
    path = tmp_path / "overrides.json"
    path.write_text(json.dumps({"50961": {"ExtraBarcodes": [{
        "SchemeIdString": "410200011100",
        "Parsing": [
            {"FieldId": "50961_BRCDE", "Start": 2},
            {"FieldId": "50961_REFNO3", "Start": 14, "Length": 12},
        ],
    }]}}), encoding="utf-8")

    assert apply_agency_scheme_overrides([agency], str(path)) == ["50961"]
    lines = serialize_agency_scheme(agency)
    assert len(lines) == 2
    assert "<PrimaryBarcode:Barcode_50961><SchemeIdStart:2><SchemeIdString:099400016485800>" in lines[0]
    assert "/50961_2>" in lines[1]
    assert "<AllowInvokeList:0>" in lines[1]
    assert "<PrimaryBarcode:Barcode_50961_2><SchemeIdStart:2><SchemeIdString:410200011100>" in lines[1]

    base = SimpleNamespace(Prompt="Scan", AllowManualEntry=1, Required=0)
    details, parsing = extra_barcode_objects(agency, base)
    assert details == [
        "<Object:<Path:/Configurations/EGA/EGAAgency/BarcodeDetails/Barcode_50961_2>><Contents:<Data:"
        "<Prompt:Scan><AllowManualEntry:1><Required:0>"
        "<ParsingRules:<ParsingDataId:50961_2_BC01><ParsingDataId:50961_2_BC02>>>>"
    ]
    assert parsing == [
        "<Object:<Path:/Configurations/EGA/EGAAgency/BarcodeParsingData/50961_2_BC01>><Contents:<Data:<FieldId:50961_BRCDE><Start:2>>>",
        "<Object:<Path:/Configurations/EGA/EGAAgency/BarcodeParsingData/50961_2_BC02>><Contents:<Data:<FieldId:50961_REFNO3><Start:14><Length:12>>>",
    ]
