"""Bind the reviewed March example to Aegis Stack's admin dependency."""

from fastapi import APIRouter, Depends, HTTPException

from .routes import reports

MARCH_REVISION = "c30f883cd0d825adebbfa73f635be3e89ac3d5fa3bfb42c727e70d6f8bd30407"


def invoice_router(database, require_admin, settings):
    if not database:
        return APIRouter()

    def current_owner(admin=Depends(require_admin)):
        # Aegis also treats its synthetic development user as an admin.
        if settings.AUTH_ENABLED is not True:
            raise HTTPException(403, headers={"Cache-Control": "no-store"})
        return admin.id

    def approved(owner, key, revision, batch):
        return (
            key == "march"
            and revision == MARCH_REVISION
            and batch == {"invoices": [50, 75], "payment": 125}
        )

    return reports(database, current_owner, approved)
