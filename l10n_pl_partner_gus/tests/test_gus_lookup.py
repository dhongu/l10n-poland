# ©  2026 Terrabit
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

import json
from unittest.mock import MagicMock, patch
from xml.sax.saxutils import escape

import requests
from lxml import etree

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.l10n_pl_partner_gus.models import l10n_pl_gus_service as gus

SERVICE = "odoo.addons.l10n_pl_partner_gus.models.l10n_pl_gus_service.requests.post"
WHITE_LIST = "odoo.addons.l10n_pl_partner_gus.models.l10n_pl_gus_service.requests.get"
NIP = "5261040828"
NIP_TRADER = "9542300619"

SEARCH_P = """<root><dane><Regon>000331501</Regon><Nip>5261040828</Nip><StatusNip />
<Nazwa>GŁÓWNY URZĄD STATYSTYCZNY</Nazwa><Wojewodztwo>MAZOWIECKIE</Wojewodztwo>
<Miejscowosc>Warszawa</Miejscowosc><KodPocztowy>00-925</KodPocztowy><Ulica>ul. Test-Krucza</Ulica>
<NrNieruchomosci>208</NrNieruchomosci><NrLokalu /><Typ>P</Typ><SilosID>6</SilosID>
<DataZakonczeniaDzialalnosci /><MiejscowoscPoczty>Warszawa</MiejscowoscPoczty></dane></root>"""

REPORT_P = """<root><dane><praw_regon9>000331501</praw_regon9><praw_nip>5261040828</praw_nip>
<praw_nazwa>GŁÓWNY URZĄD STATYSTYCZNY</praw_nazwa>
<praw_numerWRejestrzeEwidencji>0000135115</praw_numerWRejestrzeEwidencji>
<praw_dataZakonczeniaDzialalnosci>{end}</praw_dataZakonczeniaDzialalnosci>
<praw_adSiedzKodPocztowy>00925</praw_adSiedzKodPocztowy>
<praw_adSiedzNumerNieruchomosci>208</praw_adSiedzNumerNieruchomosci>
<praw_adSiedzNumerLokalu>5</praw_adSiedzNumerLokalu>
<praw_numerTelefonu>226083000</praw_numerTelefonu><praw_adresEmail>SEKRETARIAT@EXAMPLE.PL</praw_adresEmail>
<praw_adresStronyinternetowej>WWW.EXAMPLE.PL</praw_adresStronyinternetowej>
<praw_adSiedzWojewodztwo_Nazwa>MAZOWIECKIE</praw_adSiedzWojewodztwo_Nazwa>
<praw_adSiedzMiejscowosc_Nazwa>Warszawa</praw_adSiedzMiejscowosc_Nazwa>
<praw_adSiedzMiejscowoscPoczty_Nazwa>Warszawa</praw_adSiedzMiejscowoscPoczty_Nazwa>
<praw_adSiedzUlica_Nazwa>ul. Test-Krucza</praw_adSiedzUlica_Nazwa>
<praw_organRejestrowy_Nazwa>SĄD REJONOWY DLA M.ST.WARSZAWY W WARSZAWIE,XIII WYDZIAŁ GOSPODARCZY KRAJOWEGO REJESTRU SĄDOWEGO</praw_organRejestrowy_Nazwa>
<praw_rodzajRejestruEwidencji_Symbol>138</praw_rodzajRejestruEwidencji_Symbol>
</dane></root>"""

# A sole trader with an agricultural activity and a CEIDG one, in a village without streets
SEARCH_F = """<root><dane><Regon>276592498</Regon><Nip>9542300619</Nip><Nazwa>GOSPODARSTWO ROLNE</Nazwa>
<Typ>F</Typ><SilosID>2</SilosID></dane>
<dane><Regon>276592498</Regon><Nip>9542300619</Nip><Nazwa>JAN TESTOWY USŁUGI</Nazwa>
<Typ>F</Typ><SilosID>1</SilosID></dane></root>"""

REPORT_F = """<root><dane><fiz_regon9>276592498</fiz_regon9><fiz_nazwa>JAN TESTOWY USŁUGI</fiz_nazwa>
<fiz_adSiedzKodPocztowy>23213</fiz_adSiedzKodPocztowy><fiz_adSiedzNumerNieruchomosci>12</fiz_adSiedzNumerNieruchomosci>
<fiz_adSiedzWojewodztwo_Nazwa>LUBELSKIE</fiz_adSiedzWojewodztwo_Nazwa>
<fiz_adSiedzMiejscowosc_Nazwa>Wola Mała</fiz_adSiedzMiejscowosc_Nazwa>
<fiz_adSiedzMiejscowoscPoczty_Nazwa>Zakrzówek</fiz_adSiedzMiejscowoscPoczty_Nazwa>
<fizC_numerWRejestrzeEwidencji>123456</fizC_numerWRejestrzeEwidencji></dane></root>"""

NOT_FOUND = """<root><dane><ErrorCode>4</ErrorCode>
<ErrorMessageEn>No data found for the specified search criteria.</ErrorMessageEn></dane></root>"""

ACCOUNT_1 = "12102010260000042270201111"
ACCOUNT_2 = "70109010140000071219812874"

LOGGER = "odoo.addons.l10n_pl_partner_gus.models.l10n_pl_gus_service"


def mtom(method, result, namespace=gus.NS_PUBL):
    """An answer as GUS sends it: the SOAP envelope inside a multipart/related body"""
    envelope = (
        f'<s:Envelope xmlns:s="{gus.NS_SOAP}"><s:Body><{method}Response xmlns="{namespace}">'
        f"<{method}Result>{escape(result)}</{method}Result></{method}Response></s:Body></s:Envelope>"
    )
    body = (
        "--uuid:test+id=1\r\nContent-ID: <http://tempuri.org/0>\r\n"
        'Content-Type: application/xop+xml;charset=utf-8;type="application/soap+xml"\r\n\r\n'
        f"{envelope}\r\n--uuid:test+id=1--\r\n"
    )
    response = MagicMock(status_code=200, content=body.encode())
    response.raise_for_status.return_value = None
    return response


class FakeGus:
    """Answers each SOAP method from a dict; records the calls"""

    def __init__(self, search=SEARCH_P, report=None, sid="SID12345678901234567"):
        report = REPORT_P.format(end="") if report is None else report
        self.answers = {
            "Zaloguj": sid,
            "DaneSzukajPodmioty": search,
            "DanePobierzPelnyRaport": report,
            "Wyloguj": "true",
        }
        self.calls = []

    def __call__(self, url, data=None, headers=None, timeout=None):
        envelope = etree.fromstring(data)
        action = envelope.find(f".//{{{gus.NS_WSA}}}Action").text
        method = action.rsplit("/", 1)[-1]
        body = envelope.find(f"{{{gus.NS_SOAP}}}Body")[0]
        params = {etree.QName(node).localname: (node.text or [child.text for child in node]) for node in body}
        self.calls.append((method, params, headers.get("sid")))
        answer = self.answers[method]
        if isinstance(answer, Exception):
            raise answer
        return mtom(method, answer)

    def methods(self):
        return [call[0] for call in self.calls]


def white_list_response(content, status_code=200):
    """A real ``requests`` answer, so that its reading is tested too"""
    response = requests.Response()
    response.status_code = status_code
    response._content = content if isinstance(content, bytes) else json.dumps(content).encode()
    return response


def white_list(status="Czynny", accounts=(ACCOUNT_1,), nip=NIP):
    return white_list_response(
        {
            "result": {
                "entries": [{"identifier": nip, "subjects": [{"statusVat": status, "accountNumbers": list(accounts)}]}],
                "requestId": "abc",
                "requestDateTime": "10-12-2026 10:00:00",
            }
        }
    )


@tagged("post_install", "-at_install")
class TestGusLookup(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.l10n_pl_gus_api_key = "KEY45678901234567890"
        cls.env.company.l10n_pl_gus_test_mode = False
        cls.partner = cls.env["res.partner"].create({"name": "To fill", "is_company": True, "vat": f"PL{NIP}"})

    def fetch(self, partner=None, gus_fake=None, wl=None):
        gus_fake = gus_fake or FakeGus()
        wl_mock = MagicMock(return_value=wl or white_list())
        with patch(SERVICE, side_effect=gus_fake), patch(WHITE_LIST, wl_mock):
            action = (partner or self.partner).action_l10n_pl_fetch_gus()
        return action, gus_fake, wl_mock

    def test_ca1_nip_fills_address(self):
        """CA1: the NIP fills in name, address, voivodeship, country and Tax ID"""
        self.partner.vat = NIP
        _action, fake, _wl = self.fetch()
        self.assertRecordValues(
            self.partner,
            [
                {
                    "name": "GŁÓWNY URZĄD STATYSTYCZNY",
                    "street": "ul. Test-Krucza 208/5",
                    "zip": "00-925",
                    "city": "Warszawa",
                    "state_id": self.env.ref("base.state_pl_mz").id,
                    "country_id": self.env.ref("base.pl").id,
                    "vat": f"PL{NIP}",
                }
            ],
        )
        self.assertEqual(fake.methods(), ["Zaloguj", "DaneSzukajPodmioty", "DanePobierzPelnyRaport", "Wyloguj"])
        self.assertEqual(fake.calls[1][1]["pParametryWyszukiwania"], [NIP])
        self.assertEqual(fake.calls[1][2], "SID12345678901234567")
        self.assertEqual(fake.calls[2][1]["pNazwaRaportu"], "BIR12OsPrawna")

    def test_ca2_legal_person_identifiers_and_contact(self):
        """CA2: REGON, KRS, phone, e-mail and website of a legal person"""
        self.fetch()
        self.assertRecordValues(
            self.partner,
            [
                {
                    "l10n_pl_regon": "000331501",
                    "l10n_pl_krs": "0000135115",
                    "phone": "226083000",
                    "email": "sekretariat@example.pl",
                    "website": "http://www.example.pl",
                }
            ],
        )

    def test_ca3_sole_trader_ceidg_activity(self):
        """CA3: a sole trader is filled in from the CEIDG activity; village address with the post town"""
        partner = self.env["res.partner"].create({"name": "Trader", "is_company": True, "vat": NIP_TRADER})
        fake = FakeGus(search=SEARCH_F, report=REPORT_F)
        self.fetch(partner, fake, white_list(nip=NIP_TRADER))
        self.assertEqual(fake.calls[2][1], {"pRegon": "276592498", "pNazwaRaportu": "BIR12OsFizycznaDzialalnoscCeidg"})
        self.assertRecordValues(
            partner,
            [
                {
                    "name": "JAN TESTOWY USŁUGI",
                    "street": "Wola Mała 12",
                    "zip": "23-213",
                    "city": "Zakrzówek",
                    "state_id": self.env.ref("base.state_pl_lb").id,
                    "vat": f"PL{NIP_TRADER}",
                    "l10n_pl_regon": "276592498",
                    "l10n_pl_krs": False,
                }
            ],
        )

    def test_ca3_agricultural_when_no_ceidg(self):
        """CA3: without a CEIDG activity, the agricultural one"""
        search = SEARCH_F.split("</dane>")[0] + "</dane></root>"
        partner = self.env["res.partner"].create({"name": "Farmer", "is_company": True, "vat": NIP_TRADER})
        fake = FakeGus(search=search, report=REPORT_F.replace("fizC_", "fizR_"))
        self.fetch(partner, fake, white_list(nip=NIP_TRADER))
        self.assertEqual(fake.calls[2][1]["pNazwaRaportu"], "BIR12OsFizycznaDzialalnoscRolnicza")

    def test_ca4_regon_and_krs_without_nip(self):
        """CA4: the REGON or the KRS alone are enough, and the Tax ID is filled in"""
        partner = self.env["res.partner"].create({"name": "By REGON", "is_company": True, "l10n_pl_regon": "000331501"})
        _action, fake, _wl = self.fetch(partner)
        self.assertEqual(fake.calls[1][1]["pParametryWyszukiwania"], ["000331501"])
        self.assertEqual(partner.vat, f"PL{NIP}")

        partner = self.env["res.partner"].create({"name": "By KRS", "is_company": True, "l10n_pl_krs": "135115"})
        _action, fake, _wl = self.fetch(partner)
        self.assertEqual(fake.calls[1][1]["pParametryWyszukiwania"], ["0000135115"])
        self.assertEqual(partner.name, "GŁÓWNY URZĄD STATYSTYCZNY")

    def test_ca5_vat_status(self):
        """CA5: the VAT status and its date from the white list, searchable"""
        _action, _fake, wl = self.fetch(wl=white_list(status="Zwolniony"))
        self.assertEqual(wl.call_args.args[0], f"https://wykazpodatnikowvat.mf.gov.pl/api/search/nips/{NIP}")
        self.assertEqual(wl.call_args.kwargs["params"], {"date": str(self.partner.l10n_pl_vat_status_date)})
        self.assertEqual(self.partner.l10n_pl_vat_status, "exempt")
        self.assertTrue(self.partner.l10n_pl_vat_status_date)
        not_active = self.env["res.partner"].search([("l10n_pl_vat_status", "in", ("exempt", "not_registered"))])
        self.assertIn(self.partner, not_active)
        self.fetch(wl=white_list(status=None, accounts=()))
        self.assertEqual(self.partner.l10n_pl_vat_status, "not_registered")

    def test_ca6_bank_accounts_added_once(self):
        """CA6: the white-list accounts are added, existing ones kept, none duplicated or deleted"""
        own = self.env["res.partner.bank"].create(
            {"partner_id": self.partner.id, "acc_number": "PL61109010140000071219812874"}
        )
        self.fetch(wl=white_list(accounts=(ACCOUNT_1, ACCOUNT_2)))
        self.fetch(wl=white_list(accounts=(ACCOUNT_1,)))
        numbers = sorted(self.partner.bank_ids.mapped("acc_number"))
        self.assertEqual(numbers, sorted([own.acc_number, f"PL{ACCOUNT_1}", f"PL{ACCOUNT_2}"]))

    def test_ca6_too_many_bank_accounts(self):
        """CA6: above the limit, no account is added and the note says how many there are"""
        accounts = [f"{index:02d}102010260000042270201111" for index in range(11)]
        self.fetch(wl=white_list(accounts=accounts))
        self.assertFalse(self.partner.bank_ids)
        self.assertIn("11 bank accounts", self.partner.message_ids[0].body)

    def test_ca7_inactive_entity_warns(self):
        """CA7: an entity that ended its activity is filled in, with a warning"""
        action, _fake, _wl = self.fetch(gus_fake=FakeGus(report=REPORT_P.format(end="2024-03-31")))
        self.assertEqual(self.partner.name, "GŁÓWNY URZĄD STATYSTYCZNY")
        self.assertEqual(action["params"]["type"], "warning")
        self.assertIn("not active in REGON since 2024-03-31", action["params"]["message"])

    def test_ca8_not_found(self):
        """CA8: a NIP unknown to GUS changes nothing"""
        fake = FakeGus(search=NOT_FOUND)
        with self.assertRaisesRegex(UserError, "No entity found in REGON for NIP 5261040828"):
            self.fetch(gus_fake=fake)
        self.assertEqual(self.partner.name, "To fill")
        self.assertEqual(fake.methods()[-1], "Wyloguj")

    def test_ca9_invalid_nip_not_sent(self):
        """CA9: a NIP with a wrong check digit is refused before GUS is called"""
        self.partner.vat = "PL5261040827"
        post = MagicMock()
        with patch(SERVICE, post), self.assertRaisesRegex(UserError, "not valid"):
            self.partner.action_l10n_pl_fetch_gus()
        post.assert_not_called()

    def test_ca10_key_and_availability(self):
        """CA10: no key, refused key, GUS down: a clear message and nothing written"""
        self.env.company.l10n_pl_gus_api_key = False
        with self.assertRaisesRegex(UserError, "Set the GUS API key"):
            self.fetch()
        self.env.company.l10n_pl_gus_api_key = "KEY45678901234567890"
        with self.assertRaisesRegex(UserError, "refused the API key"):
            self.fetch(gus_fake=FakeGus(sid=""))
        down = FakeGus()
        down.answers["Zaloguj"] = requests.ConnectionError("down")
        with self.assertRaisesRegex(UserError, "not available"), self.assertLogs(LOGGER, "WARNING"):
            self.fetch(gus_fake=down)
        failing = FakeGus()
        failing.answers["DanePobierzPelnyRaport"] = requests.Timeout("slow")
        with self.assertRaisesRegex(UserError, "not available"), self.assertLogs(LOGGER, "WARNING"):
            self.fetch(gus_fake=failing)
        self.assertEqual(failing.methods()[-1], "Wyloguj", "the session is closed even when the search fails")
        self.assertEqual(self.partner.name, "To fill")

    def test_ca10_test_environment(self):
        """CA10: the test environment needs no key and uses the public test key"""
        self.env.company.write({"l10n_pl_gus_api_key": False, "l10n_pl_gus_test_mode": True})
        _action, fake, _wl = self.fetch()
        self.assertEqual(fake.calls[0][1]["pKluczUzytkownika"], gus.GUS_TEST_KEY)

    def test_ca11_white_list_down(self):
        """CA11: without the white list, the GUS data is still written, with a warning"""
        wl = MagicMock(side_effect=requests.ConnectionError("down"))
        with (
            patch(SERVICE, side_effect=FakeGus()),
            patch(WHITE_LIST, wl),
            self.assertLogs(LOGGER, "WARNING"),
        ):
            action = self.partner.action_l10n_pl_fetch_gus()
        self.assertEqual(self.partner.name, "GŁÓWNY URZĄD STATYSTYCZNY")
        self.assertFalse(self.partner.l10n_pl_vat_status)
        self.assertIn("could not be checked", action["params"]["message"])

    def test_ca12_settings_for_administrators(self):
        """CA12: the key and the test box are reserved to administrators"""
        for name in ("l10n_pl_gus_api_key", "l10n_pl_gus_test_mode"):
            self.assertEqual(self.env["res.company"]._fields[name].groups, "base.group_system")
        arch = self.env.ref("l10n_pl_partner_gus.res_config_settings_view_form").arch
        self.assertIn('groups="base.group_system"', arch)

    def test_ca13_overwrite_with_note(self):
        """CA13: existing data is replaced; the chatter note keeps the previous values"""
        self.partner.write({"name": "Old Name", "street": "Old street 1", "city": "Kraków"})
        self.fetch()
        self.assertEqual(self.partner.street, "ul. Test-Krucza 208/5")
        note = self.partner.message_ids[0].body
        self.assertIn("Old Name", note)
        self.assertIn("Old street 1", note)
        self.assertIn("BIR12OsPrawna", note)
        self.assertIn(f"PL{ACCOUNT_1}", note)

    def test_city_from_the_list(self):
        """Decision: with the cities of Poland (base_address_extended), the city of the list is chosen"""
        if "city_id" not in self.partner._fields:
            self.skipTest("base_address_extended is not installed")
        city = self.env["res.city"].create(
            {"name": "Warszawa", "zipcode": "00-925", "country_id": self.env.ref("base.pl").id}
        )
        self.fetch()
        self.assertEqual(self.partner.city_id, city)

    def test_contact_person_and_commercial_fields(self):
        """Edge case: the identifiers and the VAT status are shared with the contact persons"""
        self.fetch()
        person = self.env["res.partner"].create({"name": "Anna", "parent_id": self.partner.id})
        self.assertEqual(person.l10n_pl_regon, "000331501")
        self.assertEqual(person.l10n_pl_vat_status, "active")

    def test_unknown_report_and_null_white_list(self):
        """Edge cases: an unknown Typ/SilosID pair or a white list answering ``result: null`` give no traceback"""
        odd = FakeGus()
        odd.answers["DaneSzukajPodmioty"] = odd.answers["DaneSzukajPodmioty"].replace(
            "<SilosID>6</SilosID>", "<SilosID>9</SilosID>"
        )
        with self.assertRaisesRegex(UserError, "No entity found"):
            self.fetch(gus_fake=odd)
        with patch(WHITE_LIST, return_value=white_list_response({"result": None})):
            result = self.env["l10n.pl.gus.service"].white_list(NIP)
        self.assertFalse(result["accounts"])

    def test_white_list_unusable_answer(self):
        """Edge cases: an HTTP error (limit of requests) or an answer that is not the expected JSON is no answer"""
        service = self.env["l10n.pl.gus.service"]
        for response in (
            white_list_response({"code": "WL-191"}, status_code=429),
            white_list_response(b"<html>busy</html>"),
            white_list_response([]),
        ):
            with patch(WHITE_LIST, return_value=response), self.assertLogs(LOGGER, "WARNING"):
                self.assertIsNone(service.white_list(NIP))

    def test_parse_soap_fault(self):
        """A SOAP answer without a result is an unavailable GUS"""
        with self.assertRaises(gus.GusError):
            self.env["l10n.pl.gus.service"]._parse_result(b"<html>busy</html>", gus.NS_PUBL, "Zaloguj")
