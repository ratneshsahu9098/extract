import re
from decimal import Decimal
from typing import Optional


def _clean(val: str) -> str:
    return val.strip().strip(",:;- ")


def _multi_search(patterns: list[str], text: str, group: int = 1, flags: int = re.IGNORECASE | re.MULTILINE) -> Optional[str]:
    for p in patterns:
        m = re.search(p, text, flags)
        if m:
            result = _clean(m.group(group))
            if result and len(result) > 1:
                return result
    return None


def parse_invoice_no(text: str) -> Optional[str]:
    patterns = [
        r"Invoice\s*(?:No|Number|#|:)\s*[:\s]*([\w\-/.]+)",
        r"INV\s*[:\s]*([\w\-/.]+)",
        r"Bill\s*(?:No|Number|#|:)\s*[:\s]*([\w\-/.]+)",
        r"Tax\s*Invoice\s*[:\s]*([\w\-/.]+)",
        r"INVOICE\s*\n\s*([\w\-/.]+)",
        r"(?:Invoice\s*#[:\s]*|Ref\s*[:\s]*|Order\s*(?:No|#)\s*[:\s]*)([\w\-/.]+)",
        r"\b([A-Z]{2,3}\d{2,}[-\/]\d{2,}[-\/]\d{2,})\b",
        r"\b(\d{2,}[-\/]\d{2,}[-\/]\d{2,})\b",
    ]
    return _multi_search(patterns, text)


def parse_invoice_date(text: str) -> Optional[str]:
    patterns = [
        r"(?:Invoice|Inv|Bill|Date|Dt|Dated)\s*(?:Date|Dt|:)?\s*[:\s]*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
        r"Date\s*[:\s]*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})",
        r"(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})(?:\s*(?:Date|Dt))",
        r"\b(\d{2}[/-]\d{2}[/-]\d{4})\b",
    ]
    return _multi_search(patterns, text)


def parse_gstin(text: str) -> Optional[str]:
    patterns = [
        r"\b(\d{2}[A-Z]{5}\d{4}[A-Z]{1}\d[Z]{1}[A-Z\d]{1})\b",
        r"\b(\d{2}[A-Z]{5}\d{4}[A-Z]{1}\d{1}[Z]{1}[A-Z\d]{1})\b",
    ]
    return _multi_search(patterns, text)


def parse_vehicle_no(text: str) -> Optional[str]:
    patterns = [
        r"\b([A-Z]{2}-\d{2}-[A-Z]{1,2}-\d{4})\b",
        r"\b([A-Z]{2}\s*\d{2}\s*[A-Z]{1,2}\s*\d{4})\b",
        r"(?:Vehicle|Truck|Tractor|Trailer|Veh|Reg|Registration)\s*(?:No|#|:)\s*[:\s]*([A-Z]{2}[\s-]*\d{2}[\s-]*[A-Z]{1,2}[\s-]*\d{4})",
    ]
    result = _multi_search(patterns, text)
    if result:
        result = re.sub(r"\s+", "", result)
        if len(result) >= 8:
            return result.upper()
    return None


LINE_BREAK = r"(?:\n|\r\n?)"


def parse_party_name(text: str) -> Optional[str]:
    blocks = re.split(r"\n\s*\n", text)

    primary_patterns = [
        (r"(?:Party|Customer|Buyer|Consignee|To|Bill\s*To|Shipper|Receiver)\s*(?:Name|Details|:)?\s*[:\s]*([A-Za-z][A-Za-z\s&.,()\-]+?)(?:" + LINE_BREAK + r"|\s*(?:GST|Address|Mobile|Phone|Cell|Email|Pin|State|\d{6})|$)", 10),
        (r"(?:M/s\.?\s*|MESSRS\.?\s*)([A-Za-z\s&.,()\-]+?)(?:" + LINE_BREAK + r"|\s*(?:GST|Address|Mob|Phone|Email)|$)", 9),
        (r"(?:Name|Party)\s*[:\s]*([A-Za-z\s&.,()\-]{3,}?)(?:" + LINE_BREAK + r"|\s*(?:GST|Address)|$)", 8),
    ]

    secondary_patterns = [
        (r"(?:^|" + LINE_BREAK + r")([A-Z][A-Z\s&.]{5,}?)(?:" + LINE_BREAK + r"(?:GST|Address|Phone|Email|Cell))", 6),
    ]

    candidates = []

    for regex, score in primary_patterns + secondary_patterns:
        for m in re.finditer(regex, text, re.IGNORECASE | re.MULTILINE):
            name = _clean(m.group(1))
            if len(name) >= 3 and len(name) <= 80:
                name = re.sub(r'\s+', ' ', name)
                excludes = {"to", "from", "bill to", "party", "customer", "buyer", "consignee", "invoice", "tax invoice", "tax", "bill", "receipt", "payment", "debit", "credit"}
                if name.lower() not in excludes and not any(kw in name.lower() for kw in ["invoice", "tax invoice", "receipt"]):
                    candidates.append((name, score))

    for block in blocks:
        lines = block.strip().split("\n")
        if len(lines) >= 2:
            first = lines[0].strip()
            if re.match(r"^[A-Z][A-Za-z\s&.,()\-]{5,60}$", first):
                lower_lines = [l.lower() for l in lines]
                excludes = {"invoice", "tax invoice", "receipt", "debit note", "credit note", "proforma", "quotation", "estimate"}
                if any("gst" in l or "address" in l or "phone" in l or "email" in l for l in lower_lines[1:]):
                    if not any(kw in first.lower() for kw in excludes):
                        candidates.append((first, 7))

    candidates.sort(key=lambda x: -x[1])

    seen = set()
    for name, _ in candidates:
        key = name.strip().upper()
        if key not in seen:
            seen.add(key)
            return name

    return None


def parse_amount(text: str) -> Optional[Decimal]:
    patterns = [
        r"(?:Grand\s*Total|Total\s*Amount|Net\s*Amount|Invoice\s*Amount|Amount\s*Payable|Amount\s*Due)\s*(?:Rs\.?|:)?\s*[:\s₹]*([\d,]+\.?\d*)",
        r"(?:Total|Amount|Payable)\s*[:\s]*[₹Rs.]*\s*([\d,]+\.?\d*)",
        r"(?:Total|Grand\s*Total)\s[:\s]*[₹Rs.]*\s*([\d,]+\.?\d*)",
        r"([\d,]+\.\d{2})\s*(?:only|only\s*\))?\s*$",
        r"\b(?:Rs\.?|₹)\s*([\d,]+\.\d{2})\b",
    ]
    for p in patterns:
        m = re.search(p, text, re.IGNORECASE | re.MULTILINE)
        if m:
            try:
                cleaned = m.group(1).replace(",", "").strip()
                val = Decimal(cleaned)
                if val > 0:
                    return val
            except Exception:
                pass
    return None


def parse_origin(text: str) -> Optional[str]:
    patterns = [
        r"(?:From|Origin|Place\s*of\s*Supply|Place\s*of\s*Origin)\s*[:\s]*([A-Za-z\s,]+?)(?:" + LINE_BREAK + r"|\s*(?:To|Destination|GST|Invoice)|$)",
        r"(?:Dispatch\s*From|Shipped\s*From)\s*[:\s]*([A-Za-z\s,]+?)(?:" + LINE_BREAK + r"|\s*(?:To|Destination)|$)",
        r"(?:Supply\s*From|From|Origin)\s*[:\s]*([A-Za-z\s,()]+?)\s*(?:" + LINE_BREAK + r"|$)",
    ]
    return _multi_search(patterns, text)


def parse_destination(text: str) -> Optional[str]:
    blocks = re.split(r"\n\s*\n", text)

    primary_patterns = [
        r"(?:To|Destination|Place\s*of\s*Delivery|Place\s*of\s*Supply|Ship\s*To|Deliver\s*To|Consignee)\s*(?:Address|Name|:)?\s*[:\s]*([A-Za-z\s,()\-]+?)(?:" + LINE_BREAK + r"|\s*(?:GST|Invoice|Vehicle|State)|$)",
    ]

    secondary_patterns = [
        r"(?:Deliver\s*To|Ship\s*To|Destination)\s*[:\s]*([A-Za-z\s,()\-]+?)(?:" + LINE_BREAK + r"|\s*(?:Phone|GST|Invoice)|$)",
        r"(?:Supply\s*To|To)\s*[:\s]*([A-Za-z\s,()\-]+?)\s*(?:" + LINE_BREAK + r"|$)",
    ]

    candidates = []

    for pattern in primary_patterns + secondary_patterns:
        m = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if m:
            val = _clean(m.group(1))
            if val and len(val) >= 3:
                candidates.append(val)

    for block in blocks:
        block_clean = block.strip()
        lines = block_clean.split("\n")
        for i, line in enumerate(lines):
            stripped = line.strip()
            if re.match(r"^(?:To|Deliver\s*To|Ship\s*To|Consignee)\s*:?\s*$", stripped, re.IGNORECASE):
                if i + 1 < len(lines):
                    next_line = _clean(lines[i + 1])
                    if next_line and len(next_line) >= 3 and not re.match(r"^\d", next_line):
                        candidates.append(next_line)

    seen = set()
    for c in candidates:
        key = c.upper()
        if key not in seen:
            seen.add(key)
    if len(candidates) > 0:
        first = candidates[0]
        for c in candidates:
            if len(c) < len(first) or (len(c) < 30 and len(c) > len(first)):
                first = c
            elif " - " not in c and " - " in first:
                first = c
        return first

    return None


def parse_all(text: str) -> dict:
    gstin = parse_gstin(text)
    vehicle_no = parse_vehicle_no(text)

    result = {
        "invoice_no": parse_invoice_no(text),
        "invoice_date": parse_invoice_date(text),
        "gstin": gstin,
        "vehicle_no": vehicle_no,
        "party_name": parse_party_name(text),
        "origin": parse_origin(text),
        "destination": parse_destination(text),
        "amount": parse_amount(text),
    }

    if not result["party_name"]:
        result["party_name"] = _fallback_party(text, gstin)

    if not result["destination"] and not result["origin"]:
        dest = _address_based_destination(text, gstin, vehicle_no)
        if dest:
            result["destination"] = dest

    return result


def _fallback_party(text: str, gstin: Optional[str]) -> Optional[str]:
    if not gstin:
        return None

    lines = text.split("\n")
    gstin_line_idx = -1
    for i, line in enumerate(lines):
        if gstin in line:
            gstin_line_idx = i
            break

    if gstin_line_idx > 0:
        for lookback in range(gstin_line_idx - 1, max(gstin_line_idx - 3, -1), -1):
            candidate = _clean(lines[lookback])
            if candidate and 5 <= len(candidate) <= 80:
                candidate = re.sub(r'\s+', ' ', candidate)
                if not any(kw in candidate.lower() for kw in ["invoice", "tax", "bill", "gst", "date", "ref", "total", "from", "to", "address", "phone", "email", "vehicle", "reg"]):
                    return candidate

    for i, line in enumerate(lines):
        stripped = line.strip()
        if re.match(r"^(?:M/s\.?\s*|MESSRS\.?\s*)(.+)", stripped, re.IGNORECASE):
            m = re.match(r"^(?:M/s\.?\s*|MESSRS\.?\s*)(.+)", stripped, re.IGNORECASE)
            name = _clean(m.group(1))
            if name and len(name) >= 3:
                return name

    return None


def _address_based_destination(text: str, gstin: Optional[str], vehicle_no: Optional[str]) -> Optional[str]:
    lines = text.split("\n")
    dest_lines = []

    for i, line in enumerate(lines):
        stripped = line.strip()
        if re.match(r"^(?:To|Deliver\s*To|Ship\s*To|Consignee)\s*:?\s*$", stripped, re.IGNORECASE) and i > 0:
            for j in range(i + 1, min(i + 6, len(lines))):
                next_line = _clean(lines[j])
                if not next_line or re.search(r"(?:GST|Invoice|Vehicle|Total|Amount|^\-)", next_line, re.IGNORECASE):
                    break
                dest_lines.append(next_line)
            break

    if dest_lines:
        city_line = ""
        for dl in dest_lines:
            if re.search(r"\b(?:Pune|Mumbai|Delhi|Kolkata|Chennai|Bangalore|Hyderabad|Ahmedabad|Jaipur|Lucknow|Surat|Nagpur|Indore|Bhopal|Vadodara|Coimbatore|Guwahati|Patna|Ranchi|Bhubaneswar|Chandigarh|Dehradun|Srinagar|Jammu|Shillong|Aizawl|Imphal|Agartala|Kohima|Itanagar|Gangtok|Panaji|Silvassa|Daman|Diu|Kavaratti|Port\s*Blair|Bhavnagar|Jamnagar|Rajkot|Solapur|Kolhapur|Aurangabad|Nashik|Thane|Navi\s*Mumbai|Vasai|Virar|Panvel|Kalyan|Dombivli|Ulhasnagar|Malegaon|Amravati|Akola|Gondia|Chandrapur|Wardha|Yavatmal|Latur|Osmanabad|Nanded|Parbhani|Jalna|Beed|Dhule|Jalgaon|Sangli|Satara|Ratnagiri|Sindhudurg)\b", dl):
                city_line = dl
                break

        if city_line:
            city_line = re.sub(r"\b\d{6}\b", "", city_line).strip()
            return _clean(city_line)
        return _clean(dest_lines[0])

    return None
