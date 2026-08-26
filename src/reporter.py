import json
from datetime import datetime, timezone


def write_report(path, results):
    counts = {status: sum(result["status"] == status for result in results) for status in ("REGISTERED", "DUPLICATE", "FAILED", "REVIEW")}
    report = {"processed_at": datetime.now(timezone.utc).isoformat(), "summary": {"total": len(results), **{key.lower(): value for key, value in counts.items()}}, "details": results}
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    return report


def print_summary(report):
    print("Processed: {total} | Registered: {registered} | Duplicate: {duplicate} | Failed: {failed} | Review: {review}".format(**report["summary"]))
    for detail in report["details"]:
        print(f"{detail['file']}: {detail['status']}")
