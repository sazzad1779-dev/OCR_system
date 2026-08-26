import json
from datetime import datetime, timezone
from pathlib import Path

from invoice_intake.domain.enums import ProcessingStatus


class JsonReportWriter:
    def write(self, results: list[dict], output_path: Path):
        counts = {status: sum(item.get("status") == status for item in results) for status in ProcessingStatus}
        report = {
            "processed_at": datetime.now(timezone.utc).isoformat(),
            "summary": {"total": len(results), "auto_registered": counts[ProcessingStatus.REGISTERED], "skipped_duplicate": counts[ProcessingStatus.DUPLICATE], "failed": counts[ProcessingStatus.FAILED], "needs_review": counts[ProcessingStatus.REVIEW]},
            "details": results,
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return report

    @staticmethod
    def print_summary(report: dict):
        print("Processed: {total} | Registered: {auto_registered} | Duplicate: {skipped_duplicate} | Failed: {failed} | Review: {needs_review}".format(**report["summary"]))
        for detail in report["details"]:
            print(f"{detail['file']}: {detail['status']}")
