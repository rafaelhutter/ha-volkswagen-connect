"""Self-check: EU Data Act fields like "mileage.value" are kept, "echo" is not.

    python3 tests/test_euda_dotted_fields.py
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys
import types

# Stub the two third-party imports and load the module by path: the package
# __init__ pulls in homeassistant, which this check doesn't need.
for name in ("aiohttp", "bs4"):
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules["bs4"].BeautifulSoup = object  # type: ignore[attr-defined]
_SRC = pathlib.Path(__file__).resolve().parents[1] / "custom_components/volkswagen_connect/eu_data_act.py"
_spec = importlib.util.spec_from_file_location("eu_data_act", _SRC)
eu = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(eu)


def _values(records: dict) -> dict:
    data = [{"key": f"k{i}", "dataFieldName": n, "value": v} for i, (n, v) in enumerate(records.items())]
    return eu._extract_values({"doc.json": {"Data": data}})[0]


def test_dotted_value_fields_are_kept() -> None:
    assert _values({"mileage.value": "42000", "battery_level_HV.value": "80.0"}) == {
        "mileage.value": 42000,
        "battery_level_HV.value": 80.0,
    }


def test_bare_envelope_fields_are_still_dropped() -> None:
    assert _values({"value": "1", "state": "2", "echo": "echo", "vin": "X"}) == {}


def test_echo_in_a_nested_document_is_still_dropped() -> None:
    doc = {"some": {"prefix": {"echo": "echo", "soc": 80}}}
    assert eu._extract_values({"doc.json": doc})[0] == {"some.prefix.soc": 80}


if __name__ == "__main__":
    test_dotted_value_fields_are_kept()
    test_bare_envelope_fields_are_still_dropped()
    test_echo_in_a_nested_document_is_still_dropped()
    print("ok")
