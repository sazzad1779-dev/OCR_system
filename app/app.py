from app.api.service import InvoiceAPIService
from app.api.store import InMemoryInvoiceStore
from app.composition.container import ApplicationContainer
from app.infrastructure.config import Settings


def create_app(container: ApplicationContainer | None = None):
    try:
        from fastapi import FastAPI
        from fastapi.middleware.cors import CORSMiddleware
    except ImportError as error:
        raise RuntimeError("Install fastapi and uvicorn to run the application API") from error

    settings = Settings.from_env()
    if container is None:
        container = ApplicationContainer(settings, fixtures=None, accounting=None)

    app = FastAPI(title="Invoice Intake API", version="1.0.0")
    origins = [origin.strip() for origin in settings.allowed_origins.split(",") if origin.strip()]
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

    store = InMemoryInvoiceStore()
    api_service = InvoiceAPIService(container, store)
    app.state.container = container
    app.state.store = store
    app.state.api_service = api_service

    from app.api.routes.v1.health import router as health
    from app.api.routes.v1.invoices import router as invoices
    from app.api.routes.v1.reviews import router as reviews
    from app.api.routes.v1.partners import router as partners
    from app.api.routes.v1.tax_codes import router as tax_codes
    for router in (health, invoices, reviews, partners, tax_codes):
        app.include_router(router, prefix="/api/v1")
    return app


app = None
try:
    app = create_app()
except RuntimeError:
    pass
