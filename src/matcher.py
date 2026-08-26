import difflib


def match_supplier(supplier_name, registration_no, partners):
    candidates = [(partner["name"], partner) for partner in partners]
    candidates.extend((alias, partner) for partner in partners for alias in partner.get("aliases", []))
    for name, partner in candidates:
        if name == supplier_name:
            if registration_no and registration_no != partner.get("registration_no"):
                return {"partner": None, "confidence": 0.0, "reason": "registration_number_conflict"}
            return {"partner": partner, "confidence": 1.0, "reason": "exact_name_or_alias"}
    best_name, best_partner = max(candidates, key=lambda item: difflib.SequenceMatcher(None, supplier_name, item[0]).ratio(), default=(None, None))
    confidence = difflib.SequenceMatcher(None, supplier_name, best_name).ratio() if best_name else 0.0
    return {"partner": best_partner if confidence >= 0.9 and (not registration_no or registration_no == best_partner.get("registration_no")) else None, "confidence": round(confidence, 3), "reason": "fuzzy_candidate" if confidence >= 0.7 else "no_match"}
