"""Expose the invoice matcher to aegis add and aegis remove."""

from aegis.core.file_manifest import FileManifest
from aegis.core.plugins.spec import PluginKind, PluginSpec, PluginWiring, RouterWiring


def get_spec() -> PluginSpec:
    return PluginSpec(
        name="invoicematch",
        kind=PluginKind.SERVICE,
        description="Queue an invoice match and read the result after restart.",
        version="0.1.0",
        verified=False,
        aegis_version="==0.23.1",
        required_services=["auth"],
        files=FileManifest(primary=["app/services/invoicematch"]),
        wiring=PluginWiring(
            routers=[
                RouterWiring(
                    module="app.services.invoicematch.api",
                    alias="invoicematch_router",
                    prefix="/api/v1/invoicematch",
                    tags=["Invoice match"],
                )
            ]
        ),
    )
