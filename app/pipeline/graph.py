from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from app.domain.enums import ProcessingStatus, ReasonCode
from app.domain.models import APIPayload
from app.pipeline.state import InvoiceGraphState


class InvoiceGraph:
    def __init__(self, preprocessor, extractor, normalizer, matcher, validator, accounting, dry_run=False):
        self.preprocessor = preprocessor
        self.extractor = extractor
        self.normalizer = normalizer
        self.matcher = matcher
        self.validator = validator
        self.accounting = accounting
        self.dry_run = dry_run
        self._compiled = self._build_langgraph()

    def _build_langgraph(self):
        try:
            from langgraph.graph import END, START, StateGraph
        except ImportError:
            return None

        workflow = StateGraph(InvoiceGraphState)
        workflow.add_node("prepare", self._prepare)
        workflow.add_node("extract", self._extract)
        workflow.add_node("normalize", self._normalize)
        workflow.add_node("match", self._match)
        workflow.add_node("validate", self._validate)
        workflow.add_node("duplicate", self._duplicate)
        workflow.add_node("payload", self._payload)
        workflow.add_node("register", self._register)
        workflow.add_edge(START, "prepare")
        workflow.add_conditional_edges("prepare", self._route_after_prepare, {"extract": "extract", "finish": END})
        workflow.add_conditional_edges("extract", self._route_after_extract, {"normalize": "normalize", "finish": END})
        workflow.add_conditional_edges("normalize", self._route_after_normalize, {"match": "match", "finish": END})
        workflow.add_conditional_edges("match", self._route_after_match, {"validate": "validate", "finish": END})
        workflow.add_conditional_edges("validate", self._route_after_validate, {"duplicate": "duplicate", "finish": END})
        workflow.add_conditional_edges("duplicate", self._route_after_duplicate, {"payload": "payload", "finish": END})
        workflow.add_edge("payload", "register")
        workflow.add_edge("register", END)
        return workflow.compile()

    def invoke(self, path: Path, *, partners: list[dict], existing: list[dict], source_name: str | None = None) -> dict:
        state = {"source_path": path, "source_name": source_name, "correlation_id": str(uuid4()), "partners": partners, "existing": existing, "status": ProcessingStatus.REVIEW.value, "warnings": []}
        if self._compiled:
            return self._compiled.invoke(state)
        for node in (self._prepare, self._extract, self._normalize, self._match, self._validate, self._duplicate, self._payload, self._register):
            state = node(state)
            if state.get("finished"):
                break
        return state

    def _prepare(self, state):
        try:
            if state.get("source_name"):
                state["document"] = self.preprocessor.prepare(state["source_path"], source_name=state["source_name"])
            else:
                state["document"] = self.preprocessor.prepare(state["source_path"])
        except Exception as error:
            state.update({"status": ProcessingStatus.REVIEW.value, "reason": f"preparation_error: {error}", "finished": True})
        return state

    def _extract(self, state):
        try:
            state["raw_invoice"] = self.extractor.extract(state["document"], correlation_id=state["correlation_id"])
        except Exception as error:
            state.update({"status": ProcessingStatus.REVIEW.value, "reason": f"extraction_error: {error}", "finished": True})
        return state

    def _normalize(self, state):
        try:
            state["invoice"] = self.normalizer.normalize(state["raw_invoice"])
        except Exception as error:
            state.update({"status": ProcessingStatus.REVIEW.value, "reason": f"normalization_error: {error}", "finished": True})
        return state

    def _match(self, state):
        invoice = state["invoice"]
        match = self.matcher.match(invoice.supplier_name, invoice.registration_no, state["partners"])
        state["match"] = match
        if not match.partner:
            state.update({"status": ProcessingStatus.FAILED.value, "reason": match.reason, "finished": True})
        return state

    def _validate(self, state):
        result = self.validator.validate(state["invoice"])
        state["validation"] = result
        state["warnings"] = [*state["invoice"].warnings, *result.warnings]
        if result.passed:
            state["payload"] = self._build_payload(state)
        if not result.passed or state["warnings"]:
            state.update({"status": ProcessingStatus.REVIEW.value, "reason": "; ".join(result.errors) if result.errors else "manual_review_warning", "finished": True})
        return state

    def _duplicate(self, state):
        invoice = state["invoice"]
        partner_code = state["match"].partner["partner_code"]
        if any(item.get("partner_code") == partner_code and item.get("invoice_number") == invoice.invoice_number for item in state["existing"]):
            state.update({"status": ProcessingStatus.DUPLICATE.value, "reason": ReasonCode.DUPLICATE_INVOICE.value, "finished": True})
        return state

    @staticmethod
    def _build_payload(state):
        invoice = state["invoice"]
        totals = state["validation"].calculated
        return APIPayload(state["match"].partner["partner_code"], invoice.invoice_number, invoice.issue_date, invoice.due_date, "JPY", [{"description": line.description, "quantity": line.quantity, "unit": line.unit, "unit_price": line.unit_price, "amount": line.amount, "tax_code": line.tax_code} for line in invoice.lines], totals.subtotal, totals.tax_amount, totals.total_amount)

    def _payload(self, state):
        state["payload"] = self._build_payload(state)
        return state

    def _register(self, state):
        if self.dry_run:
            state["status"] = "DRY_RUN"
            return state
        result = self.accounting.register(state["payload"])
        state["registration"] = result
        if result.status_code == 201:
            state.update({"status": ProcessingStatus.REGISTERED.value, "accounting_id": result.body.get("data", {}).get("accounting_id")})
        elif result.body.get("error", {}).get("code") == ReasonCode.DUPLICATE_INVOICE.value:
            state.update({"status": ProcessingStatus.DUPLICATE.value, "reason": ReasonCode.DUPLICATE_INVOICE.value})
        else:
            state.update({"status": ProcessingStatus.FAILED.value, "reason": result.body.get("error", {}).get("code", f"HTTP_{result.status_code}"), "api_error": result.body.get("error")})
        return state

    @staticmethod
    def _route(state, next_node):
        return "finish" if state.get("finished") else next_node

    def _route_after_prepare(self, state): return self._route(state, "extract")
    def _route_after_extract(self, state): return self._route(state, "normalize")
    def _route_after_normalize(self, state): return self._route(state, "match")
    def _route_after_match(self, state): return self._route(state, "validate")
    def _route_after_validate(self, state): return self._route(state, "duplicate")
    def _route_after_duplicate(self, state): return self._route(state, "payload")


class InvoiceBatchService:
    def __init__(self, graph: InvoiceGraph, accounting, reporter):
        self.graph = graph
        self.accounting = accounting
        self.reporter = reporter

    def process_directory(self, directory: Path, output: Path | None = None):
        partners = self.accounting.list_partners()
        existing = self.accounting.list_invoices()
        results = []
        for path in sorted(directory.iterdir()):
            if path.is_file() and path.suffix.lower() in {".pdf", ".jpg", ".jpeg", ".png"}:
                state = self.graph.invoke(path, partners=partners, existing=existing)
                result = self._result(state, path)
                results.append(result)
                if result["status"] == ProcessingStatus.REGISTERED.value:
                    existing.append({"partner_code": result["partner_code"], "invoice_number": result["invoice_number"]})
        report = self.reporter.write(results, output) if output else {"details": results}
        return report

    @staticmethod
    def _result(state, path):
        invoice = state.get("invoice")
        match = state.get("match")
        validation = state.get("validation")
        payload = state.get("payload")
        return {"file": path.name, "status": state.get("status", ProcessingStatus.REVIEW.value), "source": getattr(invoice, "source", "unknown"), "confidence": getattr(invoice, "confidence", None), "extracted_supplier": getattr(invoice, "supplier_name", None), "partner_code": match.partner["partner_code"] if match and match.partner else None, "invoice_number": getattr(invoice, "invoice_number", None), "issue_date": getattr(invoice, "issue_date", None), "due_date": getattr(invoice, "due_date", None), "warnings": state.get("warnings", []), "reason": state.get("reason"), "validation": asdict(validation) if validation else None, "payload": payload.as_dict() if payload else None, "accounting_id": state.get("accounting_id"), "api_error": state.get("api_error"), "correlation_id": state.get("correlation_id")}


class InvoiceApplication:
    def __init__(self, batch_service: InvoiceBatchService):
        self.batch_service = batch_service

    def process(self, directory: Path, output: Path):
        return self.batch_service.process_directory(directory, output)
