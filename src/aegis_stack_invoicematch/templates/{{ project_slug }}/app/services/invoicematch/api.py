"""Enable this local example only when the operator supplies a queue path."""

import os

from app.core.config import settings
from app.services.auth.deps import require_admin

from .binding import invoice_router

router = invoice_router(os.getenv("PRIMITIVE_INVOICE_QUEUE"), require_admin, settings)
