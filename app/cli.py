import argparse
from pathlib import Path

from app.composition.container import ApplicationContainer
from app.infrastructure.accounting import AccountingHttpClient
from app.infrastructure.config import Settings
from app.infrastructure.reporting import JsonReportWriter


def main():
    parser = argparse.ArgumentParser(description="Invoice intake pipeline")
    parser.add_argument("--invoices-dir", default="take-home/invoices")
    parser.add_argument("--api-url", default=None)
    parser.add_argument("--output", "--report", default="report.json")
    parser.add_argument("--provider", choices=("fixture", "litellm", "gemini"), default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--max-tokens", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    settings = Settings.from_env()
    if args.api_url:
        settings = settings.__class__(**{**settings.__dict__, "accounting_url": args.api_url})
    if args.provider:
        settings = settings.__class__(**{**settings.__dict__, "provider": args.provider})
    if args.model:
        settings = settings.__class__(**{**settings.__dict__, "model": args.model})
    if args.max_tokens:
        settings = settings.__class__(**{**settings.__dict__, "llm_max_tokens": args.max_tokens})
    accounting = AccountingHttpClient(settings.accounting_url, settings.accounting_api_key)
    from app.extraction.fixture import fixture_data
    container = ApplicationContainer(settings, fixture_data(), accounting)
    container.graph.dry_run = args.dry_run
    report = container.batch_service().process_directory(Path(args.invoices_dir), Path(args.output))
    JsonReportWriter.print_summary(report)


if __name__ == "__main__":
    main()
