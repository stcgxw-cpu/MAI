import json
from pathlib import Path
import subprocess
import sys
import types
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import MAI_katse as mai


class KorralduseTest(unittest.TestCase):
    def setUp(self):
        kaust = tempfile.TemporaryDirectory()
        self.addCleanup(kaust.cleanup)
        self.kaust = Path(kaust.name)
        self.ootel = self.kaust / "ootel.json"
        self.viide = "MAI-1234567890abcdef"
        self.ootel.write_text(json.dumps({
            "viide": self.viide, "tws_id": 7, "tahis": "NOW",
            "kogus": "1", "limiit_usd": "92.42",
        }), encoding="utf-8")
        self.app = SimpleNamespace(
            reqAllOpenOrders=Mock(), reqCompletedOrders=Mock(),
            avatud=Mock(), lopetatud=Mock(), leitud_olek=None, vastuolu=False,
        )

    def test_teine_protsess_ei_saa_sama_lukku(self):
        kood = """
from pathlib import Path
import sys
from MAI_katse import ibkr_konto_lukk
try:
    with ibkr_konto_lukk(Path(sys.argv[1])):
        print("avatud")
except ValueError:
    print("lukus")
"""
        def teine_protsess():
            return subprocess.check_output(
                [sys.executable, "-c", kood, str(self.kaust)],
                cwd=Path(mai.__file__).parent, text=True, timeout=10,
            ).strip()

        with mai.ibkr_konto_lukk(self.kaust):
            self.assertEqual(teine_protsess(), "lukus")
        self.assertEqual(teine_protsess(), "avatud")

    def test_tws_ei_lopeta_vastamist(self):
        for avatud in (False, True):
            with self.subTest(avatud=avatud):
                self.app.avatud.wait.return_value = avatud
                self.app.lopetatud.wait.return_value = False
                with self.assertRaisesRegex(ValueError, "ei lõpetanud"):
                    mai.ibkr_taasta_korraldus(self.app, self.ootel)
                self.assertTrue(self.ootel.is_file())

    def test_tws_ei_leia_korraldust(self):
        with self.assertRaisesRegex(ValueError, "olek teadmata"):
            mai.ibkr_taasta_korraldus(self.app, self.ootel)
        self.assertTrue(self.ootel.is_file())

    def test_vastuolu_ei_arhiveerita(self):
        self.app.vastuolu = True
        self.app.leitud_olek = "Filled"
        with self.assertRaisesRegex(ValueError, "ei vasta"):
            mai.ibkr_taasta_korraldus(self.app, self.ootel)
        self.assertTrue(self.ootel.is_file())

    def test_lopetatud_korraldus_arhiveeritakse(self):
        self.app.leitud_olek = "Filled"
        with patch("builtins.print"):
            mai.ibkr_taasta_korraldus(self.app, self.ootel)
        self.assertFalse(self.ootel.exists())
        self.assertTrue(self.ootel.with_name(f"{self.viide}.json").is_file())


class WhatIfTest(unittest.TestCase):
    def test_tasu_saabub_teises_vastuses(self):
        class Klient:
            def __init__(self, wrapper):
                pass

            def connect(self, *args, **kwargs):
                self.nextValidId(1)
                self.managedAccounts("U123456")

            def run(self):
                pass

            def disconnect(self):
                pass

            def placeOrder(self, order_id, contract, order):
                assert order.whatIf
                esimene = SimpleNamespace(status="PreSubmitted", warningText="",
                                          commissionAndFees=0.0, commissionAndFeesCurrency="")
                self.openOrder(order_id, contract, order, esimene)
                assert not self.done.is_set()
                teine = SimpleNamespace(status="PreSubmitted", warningText="",
                                       commissionAndFees=1.7976931348623157e308,
                                       minCommissionAndFees=0.114103,
                                       maxCommissionAndFees=0.117103,
                                       commissionAndFeesCurrency="USD")
                self.openOrder(order_id, contract, order, teine)
                assert self.done.is_set()
                self.openOrder(order_id, contract, order, esimene)

        moodulid = {
            "ibapi": types.ModuleType("ibapi"),
            "ibapi.client": SimpleNamespace(EClient=Klient),
            "ibapi.contract": SimpleNamespace(Contract=SimpleNamespace),
            "ibapi.order": SimpleNamespace(Order=SimpleNamespace),
            "ibapi.wrapper": SimpleNamespace(EWrapper=type("Wrapper", (), {})),
        }
        with patch.dict(sys.modules, moodulid), patch("builtins.print") as valjund:
            mai.ibkr_konto(whatif=(mai.D(1), mai.D("11.41")), tahis="F",
                           live=True, ostueelarve=mai.D(14), dry_run=True)
        valjund.assert_any_call("Maksimaalne hinnang: 0.12 USD")
        valjund.assert_any_call("Kuivkäivitus. Korraldus jäi saatmata.")


if __name__ == "__main__":
    unittest.main()
