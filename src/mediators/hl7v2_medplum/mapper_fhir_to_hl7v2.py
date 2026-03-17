import datetime
from typing import Any, Dict, Optional


def _now_hl7_timestamp() -> str:
    """
    Return current time as HL7 v2 TS (YYYYMMDDHHMMSS).
    """
    return datetime.datetime.utcnow().strftime("%Y%m%d%H%M%S")


def _escape(s: str) -> str:
    """
    Very small helper to escape HL7 v2 special characters in free text fields.
    Raw strings cannot end with a single backslash, so use normal strings.
    """
    if s is None:
        return ""
    return (
        str(s)
        .replace("\\", "\\\\")
        .replace("|", "\\F\\")
        .replace("^", "\\S\\")
        .replace("&", "\\T\\")
        .replace("~", "\\R\\")
    )


def _get_first_identifier(resource: Dict[str, Any]) -> Optional[str]:
    identifiers = resource.get("identifier") or []
    if isinstance(identifiers, list) and identifiers:
        first = identifiers[0]
        if isinstance(first, dict):
            return first.get("value") or first.get("id")
    return None


def _get_patient_id(patient: Optional[Dict[str, Any]], service_request: Dict[str, Any]) -> str:
    """
    Derive a patient identifier for PID-3. Prefer Patient.identifier[0].value,
    fall back to Patient.id, and as a last resort use subject reference id.
    """
    if patient and isinstance(patient, dict):
        pid = _get_first_identifier(patient) or patient.get("id")
        if pid:
            return str(pid)

    subject = service_request.get("subject") or {}
    if isinstance(subject, dict):
        ref = subject.get("reference") or ""
        if "/" in ref:
            return ref.split("/", 1)[1]

    return ""


def _get_patient_name(patient: Optional[Dict[str, Any]]) -> str:
    """
    Build a simple HL7 XPN from FHIR Patient.name[0].
    """
    if not patient or not isinstance(patient, dict):
        return ""
    names = patient.get("name") or []
    if not isinstance(names, list) or not names:
        return ""
    name = names[0] or {}
    family = name.get("family") or ""
    given = ""
    given_list = name.get("given") or []
    if isinstance(given_list, list) and given_list:
        given = " ".join(str(x) for x in given_list)
    # HL7 XPN: family^given
    return f"{_escape(family)}^{_escape(given)}"


def _get_practitioner_id(practitioner: Optional[Dict[str, Any]], service_request: Dict[str, Any]) -> str:
    """
    Derive an ordering provider id for ORC-12.
    """
    if practitioner and isinstance(practitioner, dict):
        pid = _get_first_identifier(practitioner) or practitioner.get("id")
        if pid:
            return str(pid)

    requester = service_request.get("requester") or {}
    if isinstance(requester, dict):
        ref = requester.get("reference") or ""
        if "/" in ref:
            return ref.split("/", 1)[1]

    return ""


def _get_procedure_code_and_text(service_request: Dict[str, Any]) -> (str, str):
    """
    Extract a simple code and text from ServiceRequest.code.
    """
    code = service_request.get("code") or {}
    display = ""
    code_val = ""

    if isinstance(code, dict):
        coding = code.get("coding") or []
        if isinstance(coding, list) and coding:
            first = coding[0] or {}
            code_val = str(first.get("code") or "")
            display = str(first.get("display") or "")
        if not display:
            display = str(code.get("text") or "")

    return code_val, display


def build_omi_o23_message(
    service_request: Dict[str, Any],
    patient: Optional[Dict[str, Any]] = None,
    practitioner: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Build a minimal HL7 v2 OMI^O23 imaging order message string from a FHIR ServiceRequest.

    This focuses on:
    - MSH: message header with OMI^O23
    - PID: basic patient identifier and name
    - ORC: order control and identifiers
    - OBR: simple procedure code/description and timing
    """
    if not isinstance(service_request, dict):
        raise ValueError("service_request must be a dict")
    if service_request.get("resourceType") != "ServiceRequest":
        raise ValueError("service_request.resourceType must be 'ServiceRequest'")

    ts = _now_hl7_timestamp()
    sr_id = service_request.get("id") or _get_first_identifier(service_request) or ""

    # MSH segment
    # Field layout (simplified): MSH|^~\&|SENDING_APP|SENDING_FAC|RECEIVING_APP|RECEIVING_FAC|TS||OMI^O23|MSGID|P|2.5
    sending_app = "MEDPLUM"
    sending_facility = "MEDPLUM"
    receiving_app = "HL7V2_CONSUMER"
    receiving_facility = "HL7V2_CONSUMER"
    message_control_id = sr_id or ts
    hl7_version = "2.5"

    msh = "|".join(
        [
            "MSH",
            "^~\\&",
            sending_app,
            sending_facility,
            receiving_app,
            receiving_facility,
            ts,
            "",
            "OMI^O23",
            message_control_id,
            "P",
            hl7_version,
        ]
    )

    # PID segment (very minimal)
    patient_id = _get_patient_id(patient, service_request)
    patient_name = _get_patient_name(patient)
    # PID|1||patient_id||patient_name
    pid_fields = [
        "PID",
        "1",
        "",
        patient_id,
        "",
        patient_name,
    ]
    pid = "|".join(pid_fields)

    # ORC segment
    # ORC|NW|placerOrderNumber||fillerOrderNumber|||...
    order_control = "NW"  # new order
    placer_order_number = sr_id
    filler_order_number = ""
    ordering_provider_id = _get_practitioner_id(practitioner, service_request)
    orc_fields = [
        "ORC",
        order_control,
        placer_order_number or "",
        filler_order_number,
    ]
    # Pad ORC up to at least provider field (ORC-12); intermediate unused fields as empty
    while len(orc_fields) < 12:
        orc_fields.append("")
    orc_fields.append(ordering_provider_id)
    orc = "|".join(orc_fields)

    # OBR segment
    # OBR|1|placerOrderNumber||^procedureText|||requestedDateTime
    proc_code, proc_text = _get_procedure_code_and_text(service_request)
    if not proc_text and proc_code:
        proc_text = proc_code
    obr_fields = [
        "OBR",
        "1",
        placer_order_number or "",
        "",
        f"{_escape(proc_code)}^{_escape(proc_text)}",
    ]
    # occurrenceDateTime → OBR-7 (observation date/time)
    occurrence = service_request.get("occurrenceDateTime") or service_request.get("authoredOn")
    obr_7 = ""
    if isinstance(occurrence, str):
        # Best‑effort: strip non-digits and keep YYYYMMDDHHMMSS-ish
        digits = "".join(ch for ch in occurrence if ch.isdigit())
        obr_7 = digits[:14]
    # Pad up to OBR-7
    while len(obr_fields) < 7:
        obr_fields.append("")
    obr_fields.append(obr_7)
    obr = "|".join(obr_fields)

    # Combine segments with \r as per HL7 v2 convention
    return "\r".join([msh, pid, orc, obr]) + "\r"

