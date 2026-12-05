from pydantic import BaseModel, Field
from typing import Any, List, Literal, Optional

# Guard rails for one batch request. A kitchen order is a handful of tickets;
# these only stop a runaway client from monopolizing a printer.
MAX_BATCH_JOBS = 20
MAX_TICKETS_PER_JOB = 100


class InitiatePrintRequest(BaseModel):
    template_name: str = Field(..., description="Name of the Jinja2 template to render (without .html)")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Data to populate the template")
    printer_id: Optional[str] = Field(None, description="Target printer ID; if omitted, returns rendered HTML only")
    printer_code: Optional[str] = Field(None, description="Target printer code (alternative to printer_id)")


class InitiatePrintResponse(BaseModel):
    success: bool
    message: str
    job_id: Optional[str] = None
    html_preview: Optional[str] = None
    printer_id: Optional[str] = None


class BatchPrintJob(BaseModel):
    """One template for one printer, with one metadata object per slip."""

    template_name: str = Field(..., description="Jinja2 template file name, e.g. 'kitchen.txt'")
    tickets: List[dict[str, Any]] = Field(
        ...,
        min_length=1,
        max_length=MAX_TICKETS_PER_JOB,
        description="One metadata object per slip. Each is rendered on its own and printed as its own slip.",
    )
    printer_code: Optional[str] = Field(None, description="Target printer code")
    printer_id: Optional[str] = Field(None, description="Target printer ID (alternative to printer_code)")
    ref: Optional[str] = Field(None, description="Caller's label for this job, echoed back in the result")


class BatchPrintRequest(BaseModel):
    jobs: List[BatchPrintJob] = Field(..., min_length=1, max_length=MAX_BATCH_JOBS)


class BatchJobResult(BaseModel):
    index: int
    ref: Optional[str] = None
    job_id: str
    template_name: str
    tickets: int
    printer_id: Optional[str] = None
    printer_code: Optional[str] = None
    #: printed      - the printer accepted every ticket of the job
    #: not_printed  - guaranteed NOT printed (dropped from the queue); safe to retry
    #: retrying     - dropped before reaching the printer; the API is resending it
    #:                in the background. Do not resend it yourself.
    #: failed       - the printer rejected or lost the job; slips may be partial
    #: preview      - no printer was requested; nothing was sent
    status: Literal["printed", "retrying", "not_printed", "failed", "preview"]
    message: str = ""
    html_preview: Optional[str] = None


class BatchPrintResponse(BaseModel):
    success: bool
    message: str
    results: List[BatchJobResult]
