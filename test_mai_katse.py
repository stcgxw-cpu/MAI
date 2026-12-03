from contextlib import ExitStack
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
    def setUp(self):
        saadetud = Mock(side_effect=AssertionError("Ootamatu ostukorraldus."))
        self.saadetud = saadetud
        lopetatud = []
        self.lopetatud = lopetatud

        class Klient:
            def __init__(self, wrapper):
                pass

            def connect(self, *args, **kwargs):
                self.nextValidId(1)
                self.managedAccounts("U123456")

            def isConnected(self):
                return True

            def reqIds(self, _):
                self.nextValidId(2)

            def run(self):
                pass

            def disconnect(self):
                pass

            def reqAllOpenOrders(self):
                self.openOrderEnd()

            def reqCompletedOrders(self, api_only):
                for contract, order in lopetatud:
                    self.completedOrder(contract, order, SimpleNamespace(status="Filled"))
                self.completedOrdersEnd()

            def placeOrder(self, order_id, contract, order):
                if not order.whatIf:
                    saadetud(order_id, contract, order)
                    self.orderStatus(order_id, "Submitted", 0, 1, 0, 0, 0, 0, 17, "", 0)
                    return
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
        kaust = tempfile.TemporaryDirectory()
        self.addCleanup(kaust.cleanup)
        self.kodukaust = Path(kaust.name)
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.dict(sys.modules, moodulid))
        stack.enter_context(patch.object(Path, "home", return_value=self.kodukaust))
        self.valjund = stack.enter_context(patch("builtins.print"))
        self.sisend = stack.enter_context(patch("builtins.input", return_value="EI"))
        stack.enter_context(patch.object(sys.stdin, "isatty", return_value=True))

    def proovi(self, eelarve, *, dry_run=False):
        mai.ibkr_konto(whatif=(mai.D(1), mai.D("11.41")), tahis="F",
                       live=True, ostueelarve=mai.D(eelarve), dry_run=dry_run)

    def test_tasu_saabub_teises_vastuses(self):
        self.proovi(14, dry_run=True)
        self.valjund.assert_any_call("Maksimaalne hinnang: 0.12 USD")
        self.valjund.assert_any_call("Kuivkäivitus. Korraldus jäi saatmata.")
        self.sisend.assert_not_called()

    def test_tasu_viib_kogukulu_ule_eelarve(self):
        with self.assertRaisesRegex(ValueError, r"11[.]53 USD ületab eelarvet 11[.]50 USD"):
            self.proovi("11.50")
        self.sisend.assert_not_called()
        self.assertFalse(list(self.kodukaust.rglob("ootel.json")))

    def test_vale_kinnitus_peatab_ostu(self):
        self.proovi(14)
        self.sisend.assert_called_once()
        self.valjund.assert_any_call(
            "Korraldust ei saadetud. Kinnitust ei antud või eelvaade aegus."
        )
        self.assertFalse(list(self.kodukaust.rglob("ootel.json")))


    def test_oige_kinnitus_salvestab_kirje_enne_saatmist(self):
        def kontrolli_kirjet(order_id, contract, order):
            ootel, = self.kodukaust.rglob("ootel.json")
            kirje = json.loads(ootel.read_text(encoding="utf-8"))
            self.assertRegex(order.orderRef, r"^MAI-[0-9a-f]{16}$")
            self.assertEqual(order_id, 2)
            self.assertEqual(contract.symbol, "F")
            self.assertEqual(order.account, "U123456")
            self.assertEqual(order.action, "BUY")
            self.assertEqual(order.totalQuantity, 1)
            self.assertEqual(order.lmtPrice, 11.41)
            self.assertTrue(order.transmit)
            self.assertEqual(kirje, {
                "viide": order.orderRef, "tws_id": order_id, "tahis": "F",
                "kogus": "1", "limiit_usd": "11.41",
            })

        self.saadetud.side_effect = kontrolli_kirjet
        self.sisend.return_value = "OSTA LIVE F 1 11.41"
        self.proovi(14)
        self.sisend.assert_called_once()
        self.saadetud.assert_called_once()
        self.valjund.assert_any_call("TWS olek: Submitted | täidetud 0 | täitmata 1")


    def katkesta_saatmisel(self, *, taitus):
        def katkesta(order_id, contract, order):
            if taitus:
                self.lopetatud.append((contract, order))
            raise OSError("Maketi ühendus katkes.")

        self.saadetud.side_effect = katkesta
        self.sisend.return_value = "OSTA LIVE F 1 11.41"
        with self.assertRaisesRegex(ValueError, "Saatmise tulemus on teadmata"):
            self.proovi(14)
        ootel, = self.kodukaust.rglob("ootel.json")
        self.saadetud.assert_called_once()
        self.sisend.reset_mock()
        self.saadetud.reset_mock(side_effect=True)
        self.saadetud.side_effect = AssertionError("Taastamisel prooviti uuesti saata.")
        return ootel

    def test_taitunud_korraldus_taastatakse_parast_uhenduse_katkemist(self):
        ootel = self.katkesta_saatmisel(taitus=True)
        sisu = ootel.read_bytes()
        viide = json.loads(sisu)["viide"]
        self.proovi(14)
        self.assertFalse(ootel.exists())
        self.assertEqual(ootel.with_name(f"{viide}.json").read_bytes(), sisu)
        self.sisend.assert_not_called()
        self.saadetud.assert_not_called()

    def test_tundmatu_korraldus_jaab_parast_uhenduse_katkemist_ootel(self):
        ootel = self.katkesta_saatmisel(taitus=False)
        sisu = ootel.read_bytes()
        with self.assertRaisesRegex(ValueError, "olek teadmata"):
            self.proovi(14)
        self.assertEqual(ootel.read_bytes(), sisu)
        self.sisend.assert_not_called()
        self.saadetud.assert_not_called()


    def test_ootel_kask_ilma_kirjeta(self):
        mai.ibkr_konto(live=True, kontrolli_ootel=True)
        self.valjund.assert_any_call("MAI ootel korralduse kirje puudub.")
        self.saadetud.assert_not_called()
        self.sisend.assert_not_called()

    def test_ootel_kask_arhiveerib_taitunud_korralduse(self):
        ootel = self.katkesta_saatmisel(taitus=True)
        viide = json.loads(ootel.read_bytes())["viide"]
        mai.ibkr_konto(live=True, kontrolli_ootel=True)
        self.assertFalse(ootel.exists())
        self.assertTrue(ootel.with_name(f"{viide}.json").exists())
        self.saadetud.assert_not_called()
        self.sisend.assert_not_called()


    def test_sama_viitega_korralduse_andmete_vastuolu(self):
        ootel = self.katkesta_saatmisel(taitus=True)
        sisu = ootel.read_bytes()
        contract, order = self.lopetatud[0]
        for objekt, tunnus, vaartus in (
            (order, "account", "U654321"),
            (contract, "symbol", "NOW"),
            (order, "totalQuantity", 2),
            (order, "lmtPrice", 11.42),
        ):
            with self.subTest(tunnus=tunnus), patch.object(objekt, tunnus, vaartus):
                with self.assertRaisesRegex(ValueError, "ei vasta salvestatud kirjele"):
                    self.proovi(14)
                self.assertEqual(ootel.read_bytes(), sisu)
                self.sisend.assert_not_called()
                self.saadetud.assert_not_called()


if __name__ == "__main__":
    unittest.main()
