"""Write each service's openapi.yaml from the running app's own schema.

Run from the repo root: python scripts/export_openapi.py
The file is JSON text, which is also valid YAML, so no YAML library is needed.
"""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for name in ("intel", "book"):
    sys.path.insert(0, str(ROOT / "services" / name))


def load_app(service):
    # Each service has its own top-level `app.py`, so load them by path.
    path = ROOT / "services" / service / "app.py"
    spec = importlib.util.spec_from_file_location(service + "_app", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.app


def render(service):
    return json.dumps(load_app(service).openapi(), indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    for name in ("intel", "book"):
        (ROOT / "services" / name / "openapi.yaml").write_text(render(name))
