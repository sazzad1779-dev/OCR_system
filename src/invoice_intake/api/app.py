from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from invoice_intake.composition.container import ApplicationContainer
from invoice_intake.infrastructure.accounting import AccountingHttpClient
from invoice_intake.infrastructure.config import Settings
from invoice_intake.infrastructure.reporting import JsonReportWriter
from invoice_intake.pipeline.graph import InvoiceBatchService


def create_app(container: ApplicationContainer | None = None):
    try:
        from fastapi import FastAPI
        from fastapi.middleware.cors import CORSMiddleware
    except ImportError as error:
        raise RuntimeError("Install fastapi and uvicorn to run the application API") from error

    settings = Settings.from_env()
    accounting = AccountingHttpClient(settings.accounting_url, settings.accounting_api_key)
    application = container or ApplicationContainer(settings, {}, accounting)
    app = FastAPI(title="Invoice Intake API", version="1.0.0")
    origins = [origin.strip() for origin in settings.allowed_origins.split(",") if origin.strip()]
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    app.state.container = application
    app.state.invoices = {}
    app.state.reviews = {}

    from invoice_intake.api.routes.v1.health import router as health
    from invoice_intake.api.routes.v1.invoices import router as invoices
    from invoice_intake.api.routes.v1.reviews import router as reviews
    from invoice_intake.api.routes.v1.partners import router as partners
    from invoice_intake.api.routes.v1.tax_codes import router as tax_codes
    for router in (health, invoices, reviews, partners, tax_codes):
        app.include_router(router, prefix="/api/v1")
    return app


app = None
try:
    app = create_app()
except RuntimeError:
    pass
