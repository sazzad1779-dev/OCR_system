from pathlib import Path
from typing import Mapping

from app.domain.models import ExtractedInvoice, ExtractedLine
from app.extraction.schemas import RawExtractedInvoice, RawExtractedLine


class FixtureExtractionProvider:
    def __init__(self, fixtures: Mapping[str, ExtractedInvoice | RawExtractedInvoice | dict]):
        self._fixtures = fixtures

    def extract(self, document, *, correlation_id: str) -> ExtractedInvoice:
        name = getattr(document, "source_name", None) or Path(document.source_path).name
        value = self._fixtures[name]
        if isinstance(value, ExtractedInvoice):
            return value
        if isinstance(value, RawExtractedInvoice):
            return value.to_domain("fixture")
        lines = [RawExtractedLine(item["description"], item.get("quantity"), item.get("unit", "式"), item.get("unit_price"), item["amount"], item.get("tax_rate_percent")) for item in value["lines"]]
        return RawExtractedInvoice(value["supplier_name"], value.get("registration_no"), value["invoice_number"], value["issue_date"], value["due_date"], lines, value["printed_subtotal"], value["printed_tax"], value["printed_total"], value.get("confidence", 1.0), value.get("warnings", [])).to_domain("fixture")


def fixture_data() -> dict[str, dict]:
    def line(description, amount, quantity=None, unit_price=None, unit="式", rate=10):
        return {"description": description, "quantity": quantity, "unit": unit, "unit_price": unit_price, "amount": amount, "tax_rate_percent": rate}

    data = {
        "invoice_01.pdf": {"supplier_name": "株式会社山田製作所", "registration_no": "T1010001000101", "invoice_number": "YM-2026-0107", "issue_date": "2026年1月7日", "due_date": "2026年2月28日", "lines": [line("精密部品A-100", 150000, 120, 1250, "個"), line("精密部品B-220", 136000, 40, 3400, "個"), line("梱包・輸送費", 18000)], "printed_subtotal": 304000, "printed_tax": 30400, "printed_total": 334400},
        "invoice_03.pdf": {"supplier_name": "東京フーズ株式会社", "registration_no": "T3030003000303", "invoice_number": "TF-2026-0115", "issue_date": "2026年1月15日", "due_date": "2026年2月15日", "lines": [line("業務用コーヒー豆 1kg", 67200, 24, 2800, "袋", 8), line("紙コップ 100個入", 36000, 30, 1200, "箱", 10), line("ミネラルウォーター 2L", 8640, 48, 180, "本", 8), line("配送手数料", 3500, rate=10)], "printed_subtotal": 115340, "printed_tax": 10017, "printed_total": 125357},
        "invoice_04.jpg": {"supplier_name": "有限会社佐藤商店", "registration_no": "T2020002000202", "invoice_number": "SATO-260118", "issue_date": "2026/01/18", "due_date": "2026/03/31", "lines": [line("事務用品セット", 72000, 15, 4800, "セット"), line("コピー用紙 A4", 147000, 60, 2450, "箱")], "printed_subtotal": 219000, "printed_tax": 21900, "printed_total": 240900},
        "invoice_05.jpg": {"supplier_name": "みらいITソリューションズ株式会社", "registration_no": "T5050005000505", "invoice_number": "MIT-2026-011", "issue_date": "2026年1月20日", "due_date": "2026年2月28日", "lines": [line("基幹システム保守（1月分）", 280000), line("障害対応（時間外）", 72000, 6, 12000, "時間"), line("VPN 回線利用料", 45000)], "printed_subtotal": 397000, "printed_tax": 39700, "printed_total": 436700},
        "invoice_06.jpg": {"supplier_name": "ヤマダ製作所", "registration_no": "T1010001000101", "invoice_number": "YM-2026-0122", "issue_date": "2026年1月22日", "due_date": "2026年2月28日", "lines": [line("表面処理加工", 68000, 200, 340, "個"), line("特急対応費", 25000)], "printed_subtotal": 93000, "printed_tax": 9300, "printed_total": 102300},
        "invoice_07.jpg": {"supplier_name": "株式会社山田製作所", "registration_no": "T1010001000101", "invoice_number": "YM-2026-0107", "issue_date": "2026年1月7日", "due_date": "2026年2月28日", "lines": [line("精密部品A-100", 150000, 120, 1250, "個"), line("精密部品B-220", 136000, 40, 3400, "個"), line("梱包・輸送費", 18000)], "printed_subtotal": 304000, "printed_tax": 30400, "printed_total": 334400},
        "invoice_08.jpg": {"supplier_name": "東京フーズ株式会社", "registration_no": "T3030003000303", "invoice_number": "TF-2026-0125", "issue_date": "2026年1月25日", "due_date": "2026年2月25日", "lines": [line("冷凍食材セット", 103200, 12, 8600, "箱", 8), line("保冷配送料", 6800, rate=10)], "printed_subtotal": 110000, "printed_tax": 8936, "printed_total": 118936, "warnings": ["HANDWRITTEN_ANNOTATION"]},
        "invoice_09.pdf": {"supplier_name": "大阪機械工業株式会社", "registration_no": "T4040004000404", "invoice_number": "OSK-26-0128", "issue_date": "2026年1月28日", "due_date": "2026年2月20日", "lines": [line("シャフト加工", 101121, 37, 2733, "個"), line("熱処理", 32967, 37, 891, "個")], "printed_subtotal": 134088, "printed_tax": 13408, "printed_total": 147497},
        "invoice_10.jpg": {"supplier_name": "新星ロジスティクス株式会社", "registration_no": "T9090009000909", "invoice_number": "SSL-2026-0203", "issue_date": "2026年2月3日", "due_date": "2026年3月31日", "lines": [line("倉庫保管料（1月分）", 120000), line("入出庫作業", 74800, 340, 220, "件")], "printed_subtotal": 194800, "printed_tax": 19480, "printed_total": 214280},
        "invoice_11.jpg": {"supplier_name": "有限会社佐藤商店", "registration_no": "T2020002000202", "invoice_number": "SATO-260205", "issue_date": "令和8年2月5日", "due_date": "令和8年3月31日", "lines": [line("清掃用品一式", 34500), line("トイレットペーパー", 79200, 40, 1980, "箱")], "printed_subtotal": 113700, "printed_tax": 11370, "printed_total": 125070},
        "invoice_12.jpg": {"supplier_name": "みらいITソリューションズ株式会社", "registration_no": "T5050005000505", "invoice_number": "MIT-2026-014", "issue_date": "2026年2月10日", "due_date": "2026年3月31日", "lines": [line("業務システム改修", 450000), line("追加ライセンス", 120000, 5, 24000, "本"), line("値引き", -30000)], "printed_subtotal": 540000, "printed_tax": 54000, "printed_total": 594000},
    }
    data["invoice_02.pdf"] = {"supplier_name": "大阪機械工業株式会社", "registration_no": "T4040004000404", "invoice_number": "OSK-26-0112", "issue_date": "2026年1月12日", "due_date": "2026年2月20日", "lines": [], "printed_subtotal": 1419080, "printed_tax": 141908, "printed_total": 1560988}
    for index in range(1, 27):
        data["invoice_02.pdf"]["lines"].append(line(f"治具部材 No.{index:03d}", (index + 5) * (800 + index * 130), index + 5, 800 + index * 130, "個"))
    return data
