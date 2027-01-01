"""Check discovery and the exact files Aegis will copy from this package."""

import unittest
from importlib.metadata import entry_points
from pathlib import Path

from aegis.core.plugins.spec import PluginKind, PluginSpec
from aegis.core.plugins.template_resolver import plugin_tree_files


class Installation(unittest.TestCase):
    def test_registration(self):
        (plugin,) = entry_points(group="aegis.plugins", name="invoicematch")
        spec = plugin.load()()
        self.assertIsInstance(spec, PluginSpec)
        self.assertEqual(spec.kind, PluginKind.SERVICE)
        self.assertEqual(spec.name, plugin.name)
        self.assertEqual(spec.required_services, ["auth"])
        self.assertFalse(spec.verified)
        (route,) = spec.wiring.routers
        self.assertEqual(route.module, "app.services.invoicematch.api")
        self.assertEqual(route.prefix, "/api/v1/invoicematch")
        self.assertEqual(route.symbol, "router")
        package = plugin.value.split(".")[0]
        _, files = plugin_tree_files(package)
        folder = Path("app/services/invoicematch")
        self.assertEqual(spec.files.primary, [str(folder)])
        self.assertFalse(any(is_template for _, _, is_template in files))
        expected = {
            "LICENSE",
            "__init__.py",
            "__main__.py",
            "api.py",
            "binding.py",
            "calculation.py",
            "jobs.py",
            "routes.py",
        }
        self.assertEqual({path for _, path, _ in files}, {folder / f for f in expected})
